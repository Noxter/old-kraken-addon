from pathlib import Path
from lupa.lua51 import LuaRuntime


root = Path(__file__).resolve().parents[1]


def make_lua():
    lua = LuaRuntime(unpack_returned_tuples=True)
    lua.execute('''
        local methods = {}
        function methods:SetSize(w, h) self.width, self.height = w, h end
        function methods:SetWidth(w) self.width = w end
        function methods:SetHeight(h) self.height = h end
        function methods:SetPoint(...) self.points = rawget(self, 'points') or {}; self.points[#self.points + 1] = {...}; self.point = {...} end
        function methods:ClearAllPoints() self.points = {}; self.point = nil end
        function methods:SetJustifyH(v) self.justifyH = v end
        function methods:SetWordWrap(v) self.wordWrap = v end
        function methods:SetText(v) self.text = v end
        function methods:GetText() return self.text end
        function methods:SetTextColor(...) self.textColor = {...} end
        function methods:SetColorTexture(...) self.color = {...} end
        function methods:SetTexture(v) self.texture = v end
        function methods:SetTexCoord(...) self.texCoord = {...} end
        function methods:SetVertexColor(...) self.vertexColor = {...} end
        function methods:SetAlpha(v) self.alpha = v end
        function methods:SetAllPoints(target) self.allPoints = target end
        function methods:SetEnabled(v) self.enabled = v end
        function methods:SetMovable(v) self.movable = v end
        function methods:EnableMouse(v) self.mouse = v end
        function methods:EnableMouseWheel(v) self.wheel = v end
        function methods:RegisterForDrag(...) self.drag = {...} end
        function methods:RegisterForClicks(...) self.clicks = {...} end
        function methods:SetClampedToScreen(v) self.clamped = v end
        function methods:SetBackdropColor(...) self.backdropColor = {...} end
        function methods:SetBackdropBorderColor(...) self.backdropBorderColor = {...} end
        function methods:GetFontString() return nil end
        function methods:SetFrameLevel(l) self.frameLevel = l end
        function methods:GetFrameLevel() return rawget(self, 'frameLevel') or 1 end
        function methods:SetShown(v)
            if v then self:Show() else self:Hide() end
        end
        function methods:Show()
            if self.shown then return end
            self.shown = true
            if self.scripts.OnShow then self.scripts.OnShow(self) end
            for _, cb in ipairs(self.hooks.OnShow or {}) do cb(self) end
        end
        function methods:Hide()
            self.shown = false
            if self.scripts.OnHide then self.scripts.OnHide(self) end
            for _, cb in ipairs(self.hooks.OnHide or {}) do cb(self) end
        end
        function methods:IsShown() return self.shown == true end
        function methods:IsVisible() return self.shown == true end
        function methods:SetScript(name, fn)
            self.scripts[name] = fn
            if name == 'OnUpdate' then self.hasOnUpdate = fn ~= nil end
        end
        function methods:HookScript(name, fn)
            self.hooks[name] = self.hooks[name] or {}
            table.insert(self.hooks[name], fn)
        end
        function methods:CreateFontString()
            local fs = CreateFrame('FontString', nil, self)
            self.fontStrings[#self.fontStrings + 1] = fs
            return fs
        end
        function methods:CreateTexture()
            local tx = CreateFrame('Texture', nil, self)
            self.textures[#self.textures + 1] = tx
            return tx
        end
        function methods:RegisterEvent(ev) self.events[ev] = true end
        function methods:UnregisterEvent(ev) self.events[ev] = nil end
        local meta = {__index = function(_, key)
            if key == 'TitleText' or key == 'CloseButton' then return nil end
            return methods[key] or function() end
        end}
        createdFrames = {}
        function CreateFrame(kind, name, parent)
            local f = setmetatable({
                kind = kind,
                name = name,
                parent = parent,
                shown = true,
                scripts = {},
                hooks = {},
                events = {},
                children = {},
                fontStrings = {},
                textures = {},
                points = {},
                frameLevel = 1,
            }, meta)
            if parent and type(parent) == 'table' and parent.children then
                parent.children[#parent.children + 1] = f
            end
            createdFrames[#createdFrames + 1] = f
            if name then _G[name] = f end
            if name == 'OldKrakenHubFrame' then f.TitleText = CreateFrame('FontString') end
            return f
        end
        UIParent = CreateFrame('Frame', 'UIParent')
        UISpecialFrames = {}
        StaticPopupDialogs = {}
        RAID_CLASS_COLORS = {
            WARRIOR = {r = 0.78, g = 0.61, b = 0.43},
            MAGE = {r = 0.41, g = 0.80, b = 0.94},
            PRIEST = {r = 1.0, g = 1.0, b = 1.0},
            PALADIN = {r = 0.96, g = 0.55, b = 0.73},
        }
        function UIDropDownMenu_SetWidth() end
        function UIDropDownMenu_SetText() end
        function UIDropDownMenu_Initialize() end
        function GetServerTime() return 2000000000 end
        function GetTime() return 1000 end
        function date(fmt, ts) return '01.01 20:00' end
        function IsInGuild() return true end
        function GetGuildInfo() return 'TestGuild' end
        function GetRealmName() return 'Forever' end
        function UnitName() return 'Tester' end
        function print() end

        listeners = {}
        OldKraken = {
            name = 'OldKraken',
            version = '0.5.19-alpha.1',
            Translate = function(s) return s end,
            GetLanguage = function() return 'ukUA' end,
            On = function(_, event, fn)
                listeners[event] = listeners[event] or {}
                table.insert(listeners[event], fn)
            end,
            Fire = function(_, event, ...)
                for _, fn in ipairs(listeners[event] or {}) do fn(...) end
            end,
            UIStyle = {
                Colors = {
                    brandGold = {0.88, 0.69, 0.32, 1},
                    panel = {0.055, 0.07, 0.095, 0.96},
                    panelEdge = {0.33, 0.26, 0.14, 0.68},
                    button = {0.08, 0.095, 0.125, 1},
                    buttonEdge = {0.20, 0.23, 0.29, 0.85},
                    sel = {0.102, 0.141, 0.302, 1},
                    selEdge = {0.478, 0.541, 0.980, 1},
                    white = {1, 1, 1, 1},
                    text = {0.93, 0.94, 0.96},
                    mutedText = {0.63, 0.67, 0.73},
                    online = {0.41, 0.86, 0.55},
                    divider = {0.20, 0.23, 0.29, 0.85},
                    hover = {1, 1, 1, 0.06},
                },
                EmblemPath = function() return 'OldKrakenEmblem.tga' end,
                Window = function() end,
                Panel = function() end,
                PanelFrame = function(parent) return CreateFrame('Frame', nil, parent) end,
                Button = function() end,
                Dropdown = function() end,
                Input = function() end,
                Font = function() end,
            },
            Database = {
                GetRealmScope = function() return 'Forever' end,
                IsValidRealm = function(_, r) return type(r) == 'string' and r ~= '' end,
            },
        }
    ''')
    return lua


def test_toc_and_lua51_syntax():
    toc_lines = [
        line.strip()
        for line in (root / 'OldKraken.toc').read_text(encoding='utf-8').splitlines()
        if line.strip() and not line.strip().startswith('#')
    ]
    assert 'GuildPulse.lua' in toc_lines
    assert toc_lines.index('GuildPulse.lua') == toc_lines.index('UIHub.lua') + 1
    assert toc_lines.index('GuildPulse.lua') < toc_lines.index('GuildRoster.lua')
    for rel in toc_lines:
        assert (root / rel).is_file(), f'Missing TOC file: {rel}'

    lua = LuaRuntime(unpack_returned_tuples=True)
    for rel in ('GuildPulse.lua', 'GroupFinderUI.lua', 'GuildEvents.lua', 'WorkshopOrders.lua', 'GuildStatics.lua', 'GuildRoster.lua', 'GuildRosterHistory.lua', 'Locale.lua'):
        src = (root / rel).read_text(encoding='utf-8')
        assert lua.eval('function(s) local fn, err = loadstring(s); return fn ~= nil, err end')(src)[0], f'Lua 5.1 syntax error in {rel}'

    pulse_src = (root / 'GuildPulse.lua').read_text(encoding='utf-8')
    for forbidden in ('Сценарій:', 'Активний вечір', 'Тихий ранок', 'OnUpdate', 'C_Timer', 'SendProtocol', 'RequestLog(', 'RequestUpdate('):
        assert forbidden not in pulse_src, f'Forbidden token in GuildPulse.lua: {forbidden}'


def test_registration_modes_events_geometry_and_navigation():
    lua = make_lua()
    lua.execute((root / 'UIHub.lua').read_text(encoding='utf-8'))
    lua.execute((root / 'GuildPulse.lua').read_text(encoding='utf-8'))
    lua.execute('''
        local hub = OldKraken.UIHub
        assert(hub.pageOrder[1] and hub.pageOrder[1].key == 'pulse', 'pulse must be first/default page')
        assert(hub.pageOrder[1].title == 'Огляд' and hub.pageOrder[1].shortcut == '00')

        -- Track calls and fake cached module states
        calls = {
            groupShow = {},
            lfgSignup = 0,
            eventsShow = 0,
            eventShowKey = nil,
            eventsShowRO = {},
            workshopShow = nil,
            orderCreate = 0,
            staticsShow = nil,
            staticsShowNil = 0,
            rosterList = 0,
            rosterListRO = 0,
            rosterStats = 0,
            rosterHistoryRO = 0,
            requestLog = 0,
            requestUpdate = 0,
            sendProtocol = 0,
            getterReads = 0,
        }
        state = {
            groupsCount = 0,
            lfgCount = 0,
            eventsCount = 0,
            ordersCount = 0,
            availableOrders = 0,
            hasOwnLfg = false,
            statics = {
                { id = 'st-1', name = 'Static Alpha', size = 20, open = true, days = {'Пн', 'Ср'}, timeStart = '20:00', timeEnd = '23:00', roster = {{name = 'A', role = 'T'}} },
            },
            online = {
                { name = 'Hero', level = 60, classFile = 'WARRIOR', zone = 'Orgrimmar', rank = 'Officer' },
                { name = 'Healer', level = 58, classFile = 'PRIEST', zone = 'Winterspring', rank = 'Member' },
            },
            history = {
                { eventType = 'join', player1 = 'Newbie' },
                { eventType = 'promote', player1 = 'Leader', player2 = 'Hero', rank = 'Officer' },
            },
        }
        OldKraken.Communication = { SendProtocol = function() calls.sendProtocol = calls.sendProtocol + 1; return false end }
        OldKraken.GroupFinder = {
            identity = 'Tester',
            lfgCards = {},
            GetPulseSummaryCached = function()
                calls.getterReads = calls.getterReads + 1
                local groups, lfg = {}, {}
                for i = 1, state.groupsCount do
                    groups[i] = { key = 'g' .. i, title = 'Group ' .. i, minLevel = 55, maxLevel = 60, owner = 'Lead' .. i, members = 2, maxSize = 5 }
                end
                for i = 1, state.lfgCount do
                    lfg[i] = { owner = 'Player' .. i, level = 60, classFile = 'MAGE', roles = {dps = true}, firstDungeonLabel = 'Стратхольм', dungeonCount = 2 }
                end
                return { groupsCount = state.groupsCount, lfgCount = state.lfgCount, groups = groups, lfg = lfg }
            end,
            Show = function() error('Pulse must not call Finder:Show (side effects)') end,
            ShowReadOnly = function(_, tab) table.insert(calls.groupShow, tab) end,
            OpenLfgSignup = function() error('Pulse must not call Finder:OpenLfgSignup') end,
            OpenLfgSignupReadOnly = function() calls.lfgSignup = calls.lfgSignup + 1 end,
        }
        OldKraken.GuildEvents = {
            GetUpcomingCached = function()
                local list = {}
                for i = 1, state.eventsCount do
                    list[i] = { key = 'ev-' .. i, title = 'Raid ' .. i, when = 2000003600 + i * 60, size = 40, accepted = 10, relayed = (i == 2) }
                end
                return state.eventsCount, list
            end,
            Show = function() calls.eventsShow = calls.eventsShow + 1 end,
            ShowEvent = function(_, k) calls.eventShowKey = k end,
            ShowReadOnly = function(_, k) table.insert(calls.eventsShowRO, k == nil and 'NIL' or k) end,
        }
        OldKraken.Workshop = { Show = function(_, v) calls.workshopShow = v end }
        OldKraken.WorkshopOrders = {
            GetOpenCountsCached = function()
                local list = {}
                for i = 1, state.ordersCount do
                    list[i] = { key = 'o-' .. i, item = 'Flask ' .. i, professionName = 'Алхімія', quantity = 1, reward = 10, rewardSilver = 0, canCraft = (i == 1) }
                end
                return state.ordersCount, state.availableOrders, list
            end,
            OpenCreateForm = function() calls.orderCreate = calls.orderCreate + 1 end,
        }
        OldKraken.GuildStatics = {
            ListStaticsCached = function() return state.statics end,
            GetRosterCounts = function(_, s) return #(s.roster or {}), 0, #(s.roster or {}) end,
            Show = function(_, id)
                if id == nil then calls.staticsShowNil = calls.staticsShowNil + 1 else calls.staticsShow = id end
            end,
        }
        OldKraken.GuildRoster = {
            GetOnlineMembersCached = function() return #state.online, 50, state.online end,
            GetStatistics = function()
                return { classes = { { token = 'WARRIOR', name = 'Воїн', count = 1 }, { token = 'PRIEST', name = 'Жрець', count = 1 } } }
            end,
            ShowList = function() calls.rosterList = calls.rosterList + 1 end,
            ShowListReadOnly = function() calls.rosterListRO = calls.rosterListRO + 1 end,
            ShowStats = function() calls.rosterStats = calls.rosterStats + 1 end,
            ShowHistoryReadOnly = function() calls.rosterHistoryRO = calls.rosterHistoryRO + 1 end,
            RequestUpdate = function() calls.requestUpdate = calls.requestUpdate + 1 end,
        }
        OldKraken.GuildRosterHistory = {
            GetEntriesCached = function() return state.history end,
            RequestLog = function() calls.requestLog = calls.requestLog + 1 end,
        }

        -- Register a dummy second page to verify default Toggle() opens pulse
        hub:RegisterPage('roster', 'Ростер', '01', function(parent)
            local f = CreateFrame('Frame', nil, parent)
            f:Hide()
            return f
        end)

        -- Exact 7 events subscribed (WORKSHOP_ORDERS_CHANGED, NOT WORKSHOP_ORDER_NOTICE)
        local expected = {
            'GROUP_FINDER_CHANGED',
            'GROUP_FINDER_OFFLINE_CHANGED',
            'GUILD_EVENTS_CHANGED',
            'GUILD_STATICS_CHANGED',
            'ROSTER_ADDON_CHANGED',
            'GUILD_ROSTER_ALTS_UPDATED',
            'WORKSHOP_ORDERS_CHANGED',
        }
        for _, ev in ipairs(expected) do
            assert(listeners[ev] and #listeners[ev] == 1, 'missing listener for ' .. ev)
        end
        assert(listeners['WORKSHOP_ORDER_NOTICE'] == nil, 'GuildPulse must not listen to WORKSHOP_ORDER_NOTICE')

        -- Toggle() with no key opens pulse as default
        hub:Toggle()
        local pulseFrame = hub.pages.pulse.frame
        assert(hub.currentPage == 'pulse')
        assert(pulseFrame and pulseFrame:IsShown())
        assert(pulseFrame.width == 900 and pulseFrame.height == 608)

        -- Check geometry fits strictly within 900x608 without scrolling
        for _, child in ipairs(pulseFrame.children) do
            if child.point and child.point[5] and child.height then
                local bottom = (-child.point[5]) + child.height
                assert(bottom <= 608, 'child overflows page height: ' .. tostring(bottom))
            end
            assert((child.width or 0) <= 900, 'child overflows page width')
        end

        -- All four zero (even with statics & online members present) -> quiet mode
        local mode, snap = OldKraken.GuildPulse:GetLastState()
        assert(mode == 'quiet' and snap.isQuiet == true)
        assert(snap.onlineCount == 2 and #snap.statics == 1)

        -- Each single counter > 0 individually switches to active mode
        local cases = {
            { groupsCount = 1, lfgCount = 0, ordersCount = 0, eventsCount = 0 },
            { groupsCount = 0, lfgCount = 1, ordersCount = 0, eventsCount = 0 },
            { groupsCount = 0, lfgCount = 0, ordersCount = 1, eventsCount = 0 },
            { groupsCount = 0, lfgCount = 0, ordersCount = 0, eventsCount = 1 },
        }
        for idx, c in ipairs(cases) do
            state.groupsCount, state.lfgCount, state.ordersCount, state.eventsCount = c.groupsCount, c.lfgCount, c.ordersCount, c.eventsCount
            OldKraken:Fire(expected[idx])
            local m = OldKraken.GuildPulse:GetLastState()
            assert(m == 'active', 'case ' .. idx .. ' must be active')
        end

        -- Back to quiet mode via WORKSHOP_ORDERS_CHANGED
        state.groupsCount, state.lfgCount, state.ordersCount, state.eventsCount = 0, 0, 0, 0
        OldKraken:Fire('WORKSHOP_ORDERS_CHANGED')
        assert(OldKraken.GuildPulse:GetLastState() == 'quiet')

        -- WORKSHOP_ORDER_NOTICE alone must NOT refresh GuildPulse or switch modes
        local readsBeforeNotice = calls.getterReads
        state.ordersCount = 1
        OldKraken:Fire('WORKSHOP_ORDER_NOTICE', 'Нове замовлення', 'Flask 1', 'o-1')
        assert(calls.getterReads == readsBeforeNotice, 'WORKSHOP_ORDER_NOTICE must not refresh GuildPulse')
        assert(OldKraken.GuildPulse:GetLastState() == 'quiet', 'WORKSHOP_ORDER_NOTICE alone must not switch mode')
        -- Now WORKSHOP_ORDERS_CHANGED refreshes GuildPulse and switches to active
        OldKraken:Fire('WORKSHOP_ORDERS_CHANGED')
        assert(calls.getterReads == readsBeforeNotice + 1, 'WORKSHOP_ORDERS_CHANGED must refresh GuildPulse')
        assert(OldKraken.GuildPulse:GetLastState() == 'active', 'WORKSHOP_ORDERS_CHANGED must switch mode to active')
        -- Restore quiet state for the rest of the checks
        state.ordersCount = 0
        OldKraken:Fire('WORKSHOP_ORDERS_CHANGED')
        assert(OldKraken.GuildPulse:GetLastState() == 'quiet')

        -- Verify quiet history card exists and active container does not contain history text
        local function containsText(frame, needle)
            for _, fs in ipairs(frame.fontStrings or {}) do
                if type(fs.text) == 'string' and string.find(fs.text, needle, 1, true) then
                    return true
                end
            end
            for _, ch in ipairs(frame.children or {}) do
                if containsText(ch, needle) then return true end
            end
            return false
        end
        local topBar, activeContainer, quietContainer = pulseFrame.children[1], pulseFrame.children[2], pulseFrame.children[3]
        assert(not activeContainer:IsShown() and quietContainer:IsShown())
        assert(containsText(quietContainer, 'Останні події ростера'))
        local activeHistCard
        for _, ch in ipairs(activeContainer.children or {}) do
            if containsText(ch, 'Останні події ростера') then
                activeHistCard = ch
                break
            end
        end
        assert(activeHistCard ~= nil, 'activeHistCard must exist in activeContainer')
        -- Active mode with both Groups/LFG and Orders expanded: activeHistCard must be hidden
        state.groupsCount, state.lfgCount, state.ordersCount, state.eventsCount = 1, 0, 1, 0
        OldKraken:Fire('WORKSHOP_ORDERS_CHANGED')
        assert(activeContainer:IsShown() and not activeHistCard:IsShown(), 'activeHistCard must be hidden when both main cards are expanded')
        -- Active mode with Groups/LFG collapsed: activeHistCard must be shown
        state.groupsCount, state.lfgCount, state.ordersCount, state.eventsCount = 0, 0, 1, 0
        OldKraken:Fire('WORKSHOP_ORDERS_CHANGED')
        assert(activeContainer:IsShown() and activeHistCard:IsShown(), 'activeHistCard must be shown when Groups/LFG card is collapsed')
        -- Active mode with Orders collapsed: activeHistCard must be shown
        state.groupsCount, state.lfgCount, state.ordersCount, state.eventsCount = 1, 0, 0, 0
        OldKraken:Fire('WORKSHOP_ORDERS_CHANGED')
        assert(activeContainer:IsShown() and activeHistCard:IsShown(), 'activeHistCard must be shown when Orders card is collapsed')
        -- Restore quiet mode for subsequent assertions
        state.groupsCount, state.lfgCount, state.ordersCount, state.eventsCount = 0, 0, 0, 0
        OldKraken:Fire('WORKSHOP_ORDERS_CHANGED')
        assert(not activeContainer:IsShown() and quietContainer:IsShown())
        assert(not containsText(pulseFrame, 'Сценарій'))
        assert(not containsText(pulseFrame, 'Активний вечір'))
        assert(not containsText(pulseFrame, 'Тихий ранок'))

        -- Hidden page does not re-render on events
        local readsBefore = calls.getterReads
        hub:ShowPage('roster')
        assert(not pulseFrame:IsShown())
        OldKraken:Fire('GUILD_EVENTS_CHANGED')
        OldKraken:Fire('GROUP_FINDER_CHANGED')
        assert(calls.getterReads == readsBefore, 'hidden pulse must not poll getters')

        -- Re-open pulse triggers OnShow refresh
        hub:ShowPage('pulse')
        assert(calls.getterReads == readsBefore + 1, 'OnShow must refresh pulse')

        -- Click all buttons/links across quiet & active views to verify safe routing
        local function clickAllByText(frame, label)
            local clicked = 0
            if frame.kind == 'Button' and frame.text == label and frame.scripts.OnClick then
                frame.scripts.OnClick(frame)
                clicked = clicked + 1
            end
            for _, fs in ipairs(frame.fontStrings or {}) do
                if fs.text == label and frame.scripts.OnClick then
                    frame.scripts.OnClick(frame)
                    clicked = clicked + 1
                end
            end
            for _, ch in ipairs(frame.children or {}) do
                clicked = clicked + clickAllByText(ch, label)
            end
            return clicked
        end

        assert(clickAllByText(topBar, '+ Створити групу') == 1)
        assert(calls.groupShow[#calls.groupShow] == 'create')
        assert(clickAllByText(topBar, '+ Запис в LFG') == 1)
        assert(calls.lfgSignup == 1)
        assert(clickAllByText(quietContainer, 'Групи >') == 1)
        assert(calls.groupShow[#calls.groupShow] == 'all')
        assert(clickAllByText(quietContainer, 'LFG >') == 1)
        assert(calls.groupShow[#calls.groupShow] == 'lfg')
        assert(clickAllByText(quietContainer, 'Історія >') == 1)
        assert(calls.rosterHistoryRO == 1)
        assert(clickAllByText(quietContainer, 'Статистика >') == 1)
        assert(calls.rosterStats == 1)
        assert(clickAllByText(quietContainer, 'Ростер >') == 1)
        assert(calls.rosterListRO == 1 and calls.rosterList == 0)
        assert(clickAllByText(quietContainer, 'Календар >') == 1)
        assert(#calls.eventsShowRO == 1 and calls.eventsShowRO[1] == 'NIL')
        assert(calls.eventsShow == 0 and calls.eventShowKey == nil)
        assert(clickAllByText(quietContainer, 'Майстерня >') == 1)
        assert(calls.workshopShow == 'orders')
        assert(clickAllByText(quietContainer, 'Статики >') == 1)
        assert(calls.staticsShowNil == 1)
        -- Both full orders card and collapsed orders strip contain '+ Нове замовлення'
        assert(clickAllByText(activeContainer, '+ Нове замовлення') == 2)
        assert(calls.orderCreate == 2)

        -- Active event row click routes through ShowReadOnly(eventKey), never ShowEvent/Show
        state.eventsCount = 1
        OldKraken:Fire('GUILD_EVENTS_CHANGED')
        assert(OldKraken.GuildPulse:GetLastState() == 'active')
        local activeEventsRow = nil
        local function findEventRow(frame)
            if frame.eventKey == 'ev-1' and frame.scripts and frame.scripts.OnClick then
                return frame
            end
            for _, ch in ipairs(frame.children or {}) do
                local hit = findEventRow(ch)
                if hit then return hit end
            end
            return nil
        end
        activeEventsRow = findEventRow(activeContainer)
        assert(activeEventsRow ~= nil, 'active event row must exist')
        activeEventsRow.scripts.OnClick(activeEventsRow)
        assert(#calls.eventsShowRO == 2 and calls.eventsShowRO[2] == 'ev-1')
        assert(calls.eventsShow == 0 and calls.eventShowKey == nil)

        -- Active roster list link routes through ShowListReadOnly(), never ShowList()
        assert(clickAllByText(activeContainer, 'Ростер >') == 1)
        assert(calls.rosterListRO == 2 and calls.rosterList == 0)

        -- Zero network / RequestLog / RequestUpdate during all renders and navigation
        assert(calls.requestLog == 0, 'Pulse must never call RequestLog')
        assert(calls.requestUpdate == 0, 'Pulse must never call RequestUpdate')
        assert(calls.sendProtocol == 0, 'Pulse must never call SendProtocol')
    ''')


def test_real_cached_getters_no_mutation():
    lua = make_lua()
    lua.execute('OldKraken.DB = {}')
    lua.execute((root / 'GuildRosterHistory.lua').read_text(encoding='utf-8'))
    lua.execute('''
        local entries = OldKraken.GuildRosterHistory:GetEntriesCached()
        assert(type(entries) == 'table' and #entries == 0)
        assert(OldKraken.DB.roster == nil, 'GetEntriesCached must not create DB.roster')

        OldKraken.DB.roster = { history = { ['Forever\\001TestGuild'] = { entries = { { eventType = 'join', player1 = 'Alice' } } } } }
        entries = OldKraken.GuildRosterHistory:GetEntriesCached()
        assert(#entries == 1 and entries[1].player1 == 'Alice')
        entries[1] = nil
        assert(#OldKraken.DB.roster.history['Forever\\001TestGuild'].entries == 1, 'must return copy')
    ''')

    lua_events = make_lua()
    lua_events.execute('''
        OldKraken.Communication = { RegisterHandler = function() end, SendProtocol = function() error('no network') end }
        OldKraken.GroupFinder = { _pack = function() return '' end, _unpackFields = function() return nil end }
        OldKraken.ActivityCatalog = { dungeon = {}, raid = {}, pvp = {}, guild = {}, IsValidActivity = function() return true end }
        OldKraken.DB = { events = {} }
    ''')
    lua_events.execute((root / 'GuildEvents.lua').read_text(encoding='utf-8'))
    lua_events.execute('''
        local count, list = OldKraken.GuildEvents:GetUpcomingCached(3)
        assert(count == 0 and type(list) == 'table' and #list == 0)
        assert(OldKraken.DB.events.guildCalendarV1 == nil, 'GetUpcomingCached must not initialize DB')
    ''')

    lua_orders = make_lua()
    lua_orders.execute('''
        OldKraken.Communication = { RegisterHandler = function() end, SendProtocol = function() error('no network') end }
        OldKraken.GroupFinder = { _pack = function() return '' end, _unpackFields = function() return nil end }
        OldKraken.DB = { workshop = {} }
    ''')
    lua_orders.execute((root / 'WorkshopOrders.lua').read_text(encoding='utf-8'))
    lua_orders.execute('''
        local openCount, availCount, list = OldKraken.WorkshopOrders:GetOpenCountsCached(3)
        assert(openCount == 0 and availCount == 0 and type(list) == 'table' and #list == 0)
        assert(OldKraken.DB.workshop.guilds == nil, 'GetOpenCountsCached must not initialize DB')
    ''')

    lua_statics = make_lua()
    lua_statics.execute('''
        OldKraken.Communication = { RegisterHandler = function() end, SendProtocol = function() error('no network') end }
        OldKraken.GroupFinder = { _pack = function() return '' end, _unpackFields = function() return nil end }
        OldKraken.DB = { statics = {} }
    ''')
    lua_statics.execute((root / 'GuildStatics.lua').read_text(encoding='utf-8'))
    lua_statics.execute('''
        local list = OldKraken.GuildStatics:ListStaticsCached()
        assert(type(list) == 'table' and #list == 0)
        assert(OldKraken.DB.statics.guilds == nil, 'ListStaticsCached must not initialize DB')
    ''')

    lua_gf = make_lua()
    lua_gf.execute('''
        OldKraken.GroupFinder = { active = false, groups = {}, lfgCards = {} }
        OldKraken.ActivityCatalog = { dungeon = {}, raid = {}, pvp = {}, guild = {} }
    ''')
    lua_gf.execute((root / 'GroupFinderUI.lua').read_text(encoding='utf-8'))
    lua_gf.execute('''
        local s = OldKraken.GroupFinder:GetPulseSummaryCached(3, 2)
        assert(s.groupsCount == 0 and s.lfgCount == 0 and #s.groups == 0 and #s.lfg == 0)

        -- Active populated summary excludes closed/hidden/full groups
        OldKraken.GroupFinder.active = true
        OldKraken.GroupFinder.identity = 'Tester'
        OldKraken.GroupFinder.groups = {
            open1 = { id = '1', owner = 'Lead', title = 'BRS Run', category = 'dungeon', dungeon = 'ubrs', maxSize = 5, members = {'Lead', 'A'}, minLevel = 58, maxLevel = 60, closed = false, seenAt = 10 },
            full1 = { id = '2', owner = 'Lead', title = 'Full Run', category = 'dungeon', dungeon = 'ubrs', maxSize = 2, members = {'Lead', 'A'}, minLevel = 58, maxLevel = 60, closed = false, seenAt = 20 },
            closed1 = { id = '3', owner = 'Lead', title = 'Closed Run', category = 'dungeon', dungeon = 'ubrs', maxSize = 5, members = {'Lead'}, minLevel = 58, maxLevel = 60, closed = true, seenAt = 30 },
        }
        OldKraken.GroupFinder.lfgCards = {
            Tester = { owner = 'Tester', level = 60, classFile = 'WARRIOR', roles = {tank = true}, dungeons = {'ubrs'}, updatedAt = 50 },
        }
        s = OldKraken.GroupFinder:GetPulseSummaryCached(3, 2)
        assert(s.groupsCount == 1 and s.lfgCount == 1)
        assert(s.groups[1].title == 'BRS Run' and s.lfg[1].owner == 'Tester')
    ''')


def test_workshop_orders_changed_event_visibility():
    sources = [(root / name).read_text(encoding='utf-8') for name in (
        'GroupFinder.lua', 'Workshop.lua', 'WorkshopRecipes.lua', 'WorkshopOrders.lua')]

    def make_client(name, with_pulse=False, record_after=False):
        lua = LuaRuntime(unpack_returned_tuples=True)
        lua.globals().player = name
        lua.globals().record_after = record_after
        lua.execute('''
            now=1700000000; clock=100; outgoing={}; timers={}; afterTimers={}; frames={}; eventsFired={}; handlers={}
            OldKraken={
                name='OldKraken',
                version='0.5.19-alpha.1',
                DB={settings={}},
                Translate=function(s) return s end,
                GetLanguage=function() return 'ukUA' end,
                UIStyle={
                    Colors={
                        brandGold={0.88,0.69,0.32,1},
                        panel={0.055,0.07,0.095,0.96},
                        panelEdge={0.33,0.26,0.14,0.68},
                        button={0.08,0.095,0.125,1},
                        buttonEdge={0.20,0.23,0.29,0.85},
                        sel={0.102,0.141,0.302,1},
                        selEdge={0.478,0.541,0.980,1},
                        white={1,1,1,1},
                        text={0.93,0.94,0.96},
                        mutedText={0.63,0.67,0.73},
                        online={0.41,0.86,0.55},
                        divider={0.20,0.23,0.29,0.85},
                        hover={1,1,1,0.06},
                    },
                    EmblemPath=function() return 'OldKrakenEmblem.tga' end,
                    Button=function(b,v) b.variant=v end,
                    Window=function() end,
                    Panel=function() end,
                    PanelFrame=function(p) return CreateFrame('Frame',nil,p) end,
                    Dropdown=function() end,
                    Input=function() end,
                    Font=function() end,
                },
                Database={
                    GetRealmScope=function() return 'Realm' end,
                    IsValidRealm=function(_,r) return type(r)=='string' and r~='' end,
                },
                listeners={},
            }
            function OldKraken:On(ev,fn)
                self.listeners[ev]=self.listeners[ev] or {}
                table.insert(self.listeners[ev],fn)
            end
            function OldKraken:Fire(ev,...)
                eventsFired[#eventsFired+1]={ev,...}
                for _,fn in ipairs(self.listeners[ev] or {}) do fn(...) end
            end
            function print(...) end
            function UnitName() return player,'Mon' end
            function GetGuildInfo() return 'Guild' end
            function GetRealmName() return 'Realm' end
            function GetServerTime() return now end
            function GetTime() return clock end
            function date() return 'date' end
            function IsInGuild() return true end
            function GetProfessions() return 1 end
            function GetProfessionInfo() return 'Alchemy',nil,50,300,nil,nil,171 end
            local TEST_RECIPE_NAMES={[9001]='Manual potion',[9002]='Second potion',[9003]='Third potion'}
            C_TradeSkillUI={GetRecipeOutputItemData=function(id) local n=TEST_RECIPE_NAMES[id]; if n then return {hyperlink='['..n..']'} end end}
            UIParent={}; UISpecialFrames={}; StaticPopupDialogs={}
            function StaticPopup_Show(name,a,b,cb)
                return {callback=cb,GetFrameStrata=function() return 'DIALOG' end,SetFrameStrata=function() end,HookScript=function() end}
            end
            function UIDropDownMenu_SetWidth() end
            function UIDropDownMenu_SetText(f,text) f.text=text end
            function UIDropDownMenu_Initialize(f,fn) f.dropdown=fn end
            function UIDropDownMenu_CreateInfo() return {} end
            function UIDropDownMenu_AddButton() end
            function CloseDropDownMenus() end
            RAID_CLASS_COLORS={WARRIOR={r=0.78,g=0.61,b=0.43}}
            local methods={}
            function methods:SetSize(w,h) self.width,self.height=w,h end
            function methods:SetWidth(w) self.width=w end
            function methods:SetHeight(h) self.height=h end
            function methods:SetPoint(...) local pts=rawget(self,'anchorPoints') or {}; pts[#pts+1]={...}; self.anchorPoints=pts; self.point={...} end
            function methods:ClearAllPoints() self.anchorPoints={}; self.point=nil end
            function methods:SetScript(k,fn) self.scripts[k]=fn end
            function methods:HookScript(k,fn) self.hooks[k]=self.hooks[k] or {}; table.insert(self.hooks[k],fn) end
            function methods:RegisterEvent(ev) self.events[ev]=true end
            function methods:SetText(text) self.text=text; if self.scripts.OnTextChanged then self.scripts.OnTextChanged(self) end end
            function methods:GetText() return self.text or '' end
            function methods:GetParent() return self.parent end
            function methods:Show()
                if self.shown then return end
                self.shown=true
                if self.scripts.OnShow then self.scripts.OnShow(self) end
                for _,cb in ipairs(self.hooks.OnShow or {}) do cb(self) end
            end
            function methods:Hide()
                self.shown=false
                if self.scripts.OnHide then self.scripts.OnHide(self) end
                for _,cb in ipairs(self.hooks.OnHide or {}) do cb(self) end
            end
            function methods:SetShown(v) if v then self:Show() else self:Hide() end end
            function methods:IsShown() return self.shown==true end
            function methods:IsVisible() return self.shown==true end
            function methods:GetStringHeight() return 10 end
            function methods:CreateFontString() return CreateFrame('FontString',nil,self) end
            function methods:CreateTexture() return CreateFrame('Texture',nil,self) end
            function methods:GetFontString() return CreateFrame('FontString',nil,self) end
            function methods:SetFrameLevel(l) self.frameLevel=l end
            function methods:GetFrameLevel() return rawget(self,'frameLevel') or 1 end
            local meta={__index=function(_,k) if k=='TitleText' or k=='CloseButton' or k=='resChips' or k=='dlChips' then return nil end; return methods[k] or function() end end}
            function CreateFrame(kind,name,parent)
                local f=setmetatable({kind=kind,name=name,parent=parent,shown=true,scripts={},hooks={},events={},children={},fontStrings={},textures={},frameLevel=1},meta)
                if parent and type(parent)=='table' and parent.children then parent.children[#parent.children+1]=f end
                if name then _G[name]=f end
                frames[#frames+1]=f
                return f
            end
            function click(text)
                for _,f in ipairs(frames) do if f.text==text and f.scripts.OnClick and f.shown~=false then f.scripts.OnClick(f); return end end
                error('button not found: '..text)
            end
            function pickOrderRecipe(form,name,prof,itemId,recipeId)
                local p=prof or 171; local rid=recipeId or 9001; local iid=itemId or 0
                if type(OldKraken.DB)=='table' and OldKraken.DB.workshop and OldKraken.DB.workshop.guilds then
                    local scope=OldKraken.DB.workshop.guilds['Realm\\001Guild']
                    scope.recipes['Helper Crafter']=scope.recipes['Helper Crafter'] or {}
                    scope.recipes['Helper Crafter'][rid]={recipe=rid,item=iid,profession=p,seen=now,name=name,product=name}
                end
                OldKraken:Fire('INITIALIZED',OldKraken.DB)
                form.item.scripts.OnClick(form.item)
                for _,row in ipairs(frames) do
                    if type(row.entry)=='table' and type(row.entry.record)=='table' and row.entry.record.recipe==rid and row.scripts.OnClick then
                        row.scripts.OnClick(row); return
                    end
                end
                error('recipe row not found: '..tostring(rid))
            end
            C_Timer={
                NewTicker=function(_,fn) timers[#timers+1]=fn end,
            }
            if record_after then
                C_Timer.After=function(_,fn) afterTimers[#afterTimers+1]=fn end
            end
            OldKraken.Communication={queue={}}
            function OldKraken.Communication:RegisterHandler(kind,fn) handlers[kind]=fn end
            function OldKraken.Communication:SendProtocol(kind,payload) outgoing[#outgoing+1]={kind,payload}; return true end
            function countEvent(ev)
                local n=0; for _,e in ipairs(eventsFired) do if e[1]==ev then n=n+1 end end; return n
            end
            function findNotice(title)
                for _,e in ipairs(eventsFired) do if e[1]=='WORKSHOP_ORDER_NOTICE' and e[2]==title then return e end end
                return nil
            end
        ''')
        if with_pulse:
            lua.execute((root / 'UIHub.lua').read_text(encoding='utf-8'))
            lua.execute((root / 'GuildPulse.lua').read_text(encoding='utf-8'))
        for src in sources:
            lua.execute(src)
        lua.execute('for _,f in ipairs(frames) do if f.events.PLAYER_LOGIN then f.scripts.OnEvent(f,"PLAYER_LOGIN") end end')
        return lua

    def tick(lua):
        lua.execute('clock=clock+4; for _,f in ipairs(timers) do f() end')

    def flush(sender, recipient):
        outgoing = sender.globals().outgoing
        packets = [(outgoing[i][1], outgoing[i][2]) for i in range(1, len(outgoing) + 1)]
        sender.execute('outgoing={}')
        handlers = recipient.globals().handlers
        for kind, payload in packets:
            handler = handlers[kind]
            if handler:
                handler(sender.globals().player + ' Mon', 'GUILD', payload)

    alice = make_client('Alice', with_pulse=False, record_after=False)
    bob = make_client('Bob', with_pulse=True, record_after=True)
    tick(alice)
    tick(bob)

    # Bob has GuildPulse open (quiet mode) and WorkshopOrders window never created (nil/hidden).
    bob.execute('''
        local s=OldKraken.DB.workshop.guilds['Realm\\001Guild']
        s.recipes['Bob Mon']={
            [9001]={recipe=9001,item=0,profession=171,seen=now,name='Manual potion',product='Manual potion'},
            [9002]={recipe=9002,item=0,profession=171,seen=now,name='Second potion',product='Second potion'},
            [9003]={recipe=9003,item=0,profession=171,seen=now,name='Third potion',product='Third potion'},
        }
        OldKraken.GroupFinder.GetPulseSummaryCached=function() return {groupsCount=0,lfgCount=0,groups={},lfg={}} end
        OldKraken.UIHub:Toggle()
        assert(OldKraken.UIHub.currentPage=='pulse')
        local m,snap=OldKraken.GuildPulse:GetLastState()
        assert(m=='quiet' and snap.openOrdersCount==0)
        assert(OldKrakenWorkshopOrdersFrame==nil)
        eventsFired={}; afterTimers={}; outgoing={}
    ''')

    # Case 1: window == nil (never opened). Alice publishes order -> Bob receives it.
    alice.execute('''
        local s=OldKraken.DB.workshop.guilds['Realm\\001Guild']
        s.recipes['Helper Crafter']={
            [9001]={recipe=9001,item=0,profession=171,seen=now,name='Manual potion',product='Manual potion'},
            [9002]={recipe=9002,item=0,profession=171,seen=now,name='Second potion',product='Second potion'},
            [9003]={recipe=9003,item=0,profession=171,seen=now,name='Third potion',product='Third potion'},
        }
        OldKraken.WorkshopOrders:Show()
        pickOrderRecipe(OldKrakenWorkshopOrdersFrame.orderForm,'Manual potion',171,0,9001)
        click('Опублікувати')
    ''')
    tick(alice)
    flush(alice, bob)
    bob.execute('''
        assert(countEvent('WORKSHOP_ORDERS_CHANGED')>=1, 'must fire WORKSHOP_ORDERS_CHANGED when window is nil')
        assert(#afterTimers==0, 'must not schedule C_Timer.After when workshop window is hidden')
        assert(#outgoing==0, 'WORKSHOP_ORDERS_CHANGED / GuildPulse must not send network traffic')
        local n=findNotice('Нове замовлення: Manual potion')
        assert(n and n[3]~=nil and n[4]~=nil, 'WORKSHOP_ORDER_NOTICE payload must remain unchanged')
        local m,snap=OldKraken.GuildPulse:GetLastState()
        assert(m=='active' and snap.openOrdersCount==1, 'GuildPulse must refresh and switch to active mode')
    ''')

    # Case 2: embedded workshop window explicitly created and hidden while GuildPulse is shown.
    bob.execute('''
        OldKraken.WorkshopOrders:Show()
        ordersWin=OldKraken.WorkshopOrders:CreatePanel()
        OldKraken.UIHub:ShowPage('pulse')
        ordersWin:Hide()
        assert(not ordersWin:IsShown())
        eventsFired={}; afterTimers={}; outgoing={}
    ''')
    alice.execute('''
        OldKraken.WorkshopOrders:Show()
        pickOrderRecipe(OldKrakenWorkshopOrdersFrame.orderForm,'Second potion',171,0,9002)
        click('Опублікувати')
    ''')
    tick(alice)
    flush(alice, bob)
    bob.execute('''
        assert(countEvent('WORKSHOP_ORDERS_CHANGED')>=1, 'must fire WORKSHOP_ORDERS_CHANGED when window is hidden')
        assert(#afterTimers==0, 'must not schedule C_Timer.After when workshop window is hidden')
        assert(#outgoing==0, 'must not send network traffic')
        local m,snap=OldKraken.GuildPulse:GetLastState()
        assert(m=='active' and snap.openOrdersCount==2, 'GuildPulse must update open order count to 2')
    ''')

    # Case 3: window is shown -> still fires WORKSHOP_ORDERS_CHANGED AND schedules existing 0.15s UI refresh.
    bob.execute('''
        ordersWin:Show()
        assert(ordersWin:IsShown())
        eventsFired={}; afterTimers={}; outgoing={}
    ''')
    alice.execute('''
        OldKraken.WorkshopOrders:Show()
        pickOrderRecipe(OldKrakenWorkshopOrdersFrame.orderForm,'Third potion',171,0,9003)
        click('Опублікувати')
    ''')
    tick(alice)
    flush(alice, bob)
    bob.execute('''
        assert(countEvent('WORKSHOP_ORDERS_CHANGED')>=1, 'must fire WORKSHOP_ORDERS_CHANGED when window is shown')
        assert(#afterTimers==1, 'existing 0.15s UI refresh debounce must still run when window is shown')
        assert(#outgoing==0, 'must not send network traffic')
    ''')


def test_safe_navigation_real_methods():
    def extend_ui_stubs(lua):
        lua.execute('''
            -- Minimal extra WoW/UIStyle helpers required by real GuildRoster.lua and GuildEvents.lua
            -- Ensure optional child-frame fields return nil instead of dummy functions
            local baseMeta = getmetatable(UIParent)
            local baseIndex = baseMeta.__index
            local nilFields = {
                statsPanel = true, historyPanel = true, massRankPanel = true,
                filtersPopover = true, profilePanel = true, massRankSubTab = true,
                historySubTab = true, rosterSubTab = true, statsSubTab = true,
                datePopup = true, detailPanel = true, detailsScroll = true,
                tabBar = true, myBadge = true, descriptionHint = true,
                alertDot = true, totalChip = true, onlineChip = true, shownChip = true,
                lastScope = true, lastStats = true, visible = true,
                altLookupCache = true, lastVisibleFirst = true, visibleCache = true,
                member = true, creationMode = true, versionBadge = true,
                addonDot = true, onlineDot = true, fill = true, badge = true,
            }
            baseMeta.__index = function(self, key)
                if nilFields[key] then return nil end
                if key == 'GetStringHeight' then return function() return 10 end end
                if key == 'GetStringWidth' then return function() return 20 end end
                return baseIndex(self, key)
            end
            SlashCmdList = {}
            function GetNumGuildMembers() return 2 end
            function GetGuildRosterInfo(i)
                if i == 1 then return 'Alice-Forever', 'Officer', 1, 60, 'Воїн', 'Orgrimmar', '', '', true, 0, 'WARRIOR' end
                if i == 2 then return 'Bob-Forever', 'Member', 3, 58, 'Жрець', 'Winterspring', '', '', false, 0, 'PRIEST' end
            end
            function GetGuildRosterLastOnline() return 0, 0, 1, 2 end
            function CanViewOfficerNote() return false end
            function CanEditPublicNote() return false end
            function CanGuildPromote() return false end
            function CanGuildDemote() return false end
            function CanGuildRemove() return false end
            function CanGuildInvite() return false end
            function GetGuildControlGetNumRanks() return 4 end
            function GuildControlGetNumRanks() return 4 end
            function GuildControlGetRankName(i) return 'Rank' .. tostring(i) end
            function UIDropDownMenu_JustifyText() end
            function UIDropDownMenu_CreateInfo() return {} end
            function UIDropDownMenu_AddButton() end
            function CloseDropDownMenus() end
            function StaticPopup_Show(_, _, _, cb)
                return { callback = cb, HookScript = function() end, GetFrameStrata = function() return 'DIALOG' end, SetFrameStrata = function() end }
            end
            function OldKraken.UIStyle.Chip(parent, text, options)
                local c = CreateFrame('Button', nil, parent)
                c.label = c:CreateFontString(); c.label:SetText(text or '')
                c.active = options and options.active and true or false
                function c:SetLabel(v) self.label:SetText(v or '') end
                function c:SetActive(a) self.active = a and true or false end
                return c
            end
            function OldKraken.UIStyle.StepIndicator(parent, number, title)
                local s = CreateFrame('Frame', nil, parent)
                s.number = s:CreateFontString(); s.number:SetText(tostring(number))
                s.title = s:CreateFontString(); s.title:SetText(title or '')
                function s:SetTitle(v) self.title:SetText(v or '') end
                return s
            end
            function OldKraken.UIStyle.SegmentedTabs(parent, items, onSelect, options)
                local box = CreateFrame('Frame', nil, parent)
                box.tabs = {}
                for _, item in ipairs(items) do
                    local tab = CreateFrame('Button', nil, box)
                    tab.label = tab:CreateFontString(); tab.label:SetText(item.label)
                    tab:SetScript('OnClick', function() if onSelect then onSelect(item.key) end end)
                    box.tabs[item.key] = tab
                end
                function box:SetActive(key)
                    self.activeKey = key
                    for k, t in pairs(self.tabs) do t.selected = (k == key) end
                end
                box:SetActive(options and options.active or (items[1] and items[1].key))
                return box
            end
            function OldKraken.UIStyle.ApplySelection(card, selected)
                card.isSelected = selected and true or false
            end
        ''')

    def find_and_click_helper():
        return '''
            function clickByText(frame, label)
                if frame.kind == 'Button' and frame.text == label and frame.scripts.OnClick then
                    frame.scripts.OnClick(frame)
                    return 1
                end
                for _, fs in ipairs(frame.fontStrings or {}) do
                    if fs.text == label and frame.scripts.OnClick then
                        frame.scripts.OnClick(frame)
                        return 1
                    end
                end
                local n = 0
                for _, ch in ipairs(frame.children or {}) do
                    n = n + clickByText(ch, label)
                end
                return n
            end
        '''

    # --- Part A: Real GuildRoster.lua + GuildRosterHistory.lua ---
    lua_r = make_lua()
    extend_ui_stubs(lua_r)
    lua_r.execute('''
        spies = {
            requestUpdate = 0,
            requestLog = 0,
            requestRosterPresence = 0,
            guildRoster = 0,
            cGuildRoster = 0,
            sendProtocol = 0,
        }
        function GuildRoster() spies.guildRoster = spies.guildRoster + 1 end
        C_GuildInfo = {
            GuildRoster = function() spies.cGuildRoster = spies.cGuildRoster + 1 end,
        }
        OldKraken.Communication = {
            queue = {},
            RegisterHandler = function() end,
            RequestRosterPresence = function() spies.requestRosterPresence = spies.requestRosterPresence + 1 end,
            SendProtocol = function() spies.sendProtocol = spies.sendProtocol + 1; return true end,
            GetRosterPresence = function() return nil end,
            PruneRosterPresence = function() end,
        }
        OldKraken.DB = {
            settings = {
                roster = { status = 'all', sort = 'name', ascending = true, class = 'ALL', search = '' },
            },
            roster = {
                history = {
                    ['Forever\\001TestGuild'] = {
                        entries = { { eventType = 'join', player1 = 'Alice', ts = 1999999900 } },
                    },
                },
            },
        }
    ''')
    lua_r.execute((root / 'UIHub.lua').read_text(encoding='utf-8'))
    lua_r.execute((root / 'GuildPulse.lua').read_text(encoding='utf-8'))
    lua_r.execute((root / 'GuildRoster.lua').read_text(encoding='utf-8'))
    lua_r.execute((root / 'GuildRosterHistory.lua').read_text(encoding='utf-8'))
    lua_r.execute(find_and_click_helper())
    lua_r.execute('''
        local realRequestUpdate = OldKraken.GuildRoster.RequestUpdate
        OldKraken.GuildRoster.RequestUpdate = function(self, ...)
            spies.requestUpdate = spies.requestUpdate + 1
            return realRequestUpdate(self, ...)
        end
        local realRequestLog = OldKraken.GuildRosterHistory.RequestLog
        OldKraken.GuildRosterHistory.RequestLog = function(self, ...)
            spies.requestLog = spies.requestLog + 1
            return realRequestLog(self, ...)
        end

        local hub = OldKraken.UIHub
        hub:Toggle()
        assert(hub.currentPage == 'pulse')
        local pulseFrame = hub.pages.pulse.frame
        local quietContainer = pulseFrame.children[3]

        -- Click "Ростер >" -> real ShowListReadOnly() -> ZERO network / RequestUpdate / GuildRoster / RequestRosterPresence / RequestLog
        assert(clickByText(quietContainer, 'Ростер >') == 1)
        assert(hub.currentPage == 'roster')
        assert(spies.requestUpdate == 0, 'Pulse roster link must not call RequestUpdate')
        assert(spies.requestRosterPresence == 0, 'Pulse roster link must not call RequestRosterPresence')
        assert(spies.guildRoster == 0, 'Pulse roster link must not call GuildRoster()')
        assert(spies.cGuildRoster == 0, 'Pulse roster link must not call C_GuildInfo.GuildRoster()')
        assert(spies.requestLog == 0, 'Pulse roster link must not call RequestLog')
        assert(spies.sendProtocol == 0, 'Pulse roster link must not call SendProtocol')
        local rosterPage = hub.pages.roster.frame
        assert(rosterPage and rosterPage.rosterSubTab and rosterPage.rosterSubTab.active == true)

        -- Click "Статистика >" -> real ShowStats() -> ZERO network / RequestUpdate / RequestLog
        hub:ShowPage('pulse')
        assert(clickByText(quietContainer, 'Статистика >') == 1)
        assert(hub.currentPage == 'roster')
        assert(rosterPage.statsSubTab and rosterPage.statsSubTab.active == true)
        assert(spies.requestUpdate == 0 and spies.requestRosterPresence == 0 and spies.cGuildRoster == 0 and spies.guildRoster == 0 and spies.requestLog == 0 and spies.sendProtocol == 0)

        -- Click "Історія >" -> real ShowHistoryReadOnly() -> ZERO RequestLog / RequestUpdate / network
        hub:ShowPage('pulse')
        assert(clickByText(quietContainer, 'Історія >') == 1)
        assert(hub.currentPage == 'roster')
        assert(rosterPage.historySubTab and rosterPage.historySubTab.active == true)
        assert(spies.requestLog == 0, 'Pulse history link must not call RequestLog')
        assert(spies.requestUpdate == 0 and spies.requestRosterPresence == 0 and spies.cGuildRoster == 0 and spies.guildRoster == 0 and spies.sendProtocol == 0)

        -- Control check: normal GuildRoster:ShowList() DOES still call RequestUpdate + RequestRosterPresence + C_GuildInfo.GuildRoster
        OldKraken.GuildRoster:ShowList()
        assert(spies.requestUpdate == 1, 'normal ShowList() must preserve RequestUpdate')
        assert(spies.requestRosterPresence == 1, 'normal ShowList() must preserve RequestRosterPresence')
        assert(spies.cGuildRoster == 1, 'normal ShowList() must preserve C_GuildInfo.GuildRoster')

        -- Control check: clicking history sub-tab directly inside Roster DOES still call RequestLog
        if rosterPage.historySubTab and rosterPage.historySubTab.scripts.OnClick then
            rosterPage.historySubTab.scripts.OnClick(rosterPage.historySubTab)
            assert(spies.requestLog == 1, 'direct history sub-tab click must preserve RequestLog')
        end
    ''')

    # --- Part B: Real GuildEvents.lua (both inactive and active states) ---
    lua_e = make_lua()
    extend_ui_stubs(lua_e)
    lua_e.execute('''
        clock = 100
        function GetTime() return clock end
        spies = { sendProtocol = {}, requestUpdate = 0, requestLog = 0, requestRosterPresence = 0, guildRoster = 0, cGuildRoster = 0 }
        function GuildRoster() spies.guildRoster = spies.guildRoster + 1 end
        C_GuildInfo = { GuildRoster = function() spies.cGuildRoster = spies.cGuildRoster + 1 end }
        OldKraken.Communication = {
            queue = {},
            RegisterHandler = function() end,
            RequestRosterPresence = function() spies.requestRosterPresence = spies.requestRosterPresence + 1 end,
            SendProtocol = function(_, kind, payload)
                table.insert(spies.sendProtocol, { kind = kind, payload = payload })
                return true
            end,
        }
        OldKraken.DB = { events = {}, settings = {} }
    ''')
    lua_e.execute((root / 'ActivityCatalog.lua').read_text(encoding='utf-8'))
    lua_e.execute((root / 'GroupFinder.lua').read_text(encoding='utf-8'))
    lua_e.execute((root / 'UIHub.lua').read_text(encoding='utf-8'))
    lua_e.execute((root / 'GuildPulse.lua').read_text(encoding='utf-8'))
    lua_e.execute((root / 'GuildEvents.lua').read_text(encoding='utf-8'))
    lua_e.execute(find_and_click_helper())
    lua_e.execute('''
        local hub = OldKraken.UIHub
        hub:Toggle()
        assert(hub.currentPage == 'pulse')
        local pulseFrame = hub.pages.pulse.frame
        local activeContainer = pulseFrame.children[2]
        local quietContainer = pulseFrame.children[3]

        -- Case 1: active == false (before PLAYER_LOGIN) -> clicking "Календар >" opens events WITHOUT connect() or SendProtocol('CEVQUERY')
        assert(clickByText(quietContainer, 'Календар >') == 1)
        assert(hub.currentPage == 'events')
        assert(OldKrakenEventsFrame ~= nil and OldKrakenEventsFrame:IsShown())
        assert(OldKraken.DB.events.guildCalendarV1 == nil, 'Pulse events click must not invoke connect() / initialize DB')
        assert(#spies.sendProtocol == 0, 'Pulse events click (inactive) must not call SendProtocol')

        -- Control check: normal GuildEvents:Show() DOES call connect() and send CEVQUERY
        clock = clock + 60
        OldKraken.GuildEvents:Show()
        assert(OldKraken.DB.events.guildCalendarV1 ~= nil, 'normal Events:Show() must still invoke connect()')
        assert(#spies.sendProtocol >= 1 and spies.sendProtocol[1].kind == 'CEVQUERY', 'normal Events:Show() must still send CEVQUERY')
    ''')

    lua_e2 = make_lua()
    extend_ui_stubs(lua_e2)
    lua_e2.execute('''
        clock = 100
        function GetTime() return clock end
        spies = { sendProtocol = {} }
        OldKraken.Communication = {
            queue = {},
            RegisterHandler = function() end,
            SendProtocol = function(_, kind, payload)
                table.insert(spies.sendProtocol, { kind = kind, payload = payload })
                return true
            end,
        }
        OldKraken.DB = {
            settings = {},
            events = {
                guildCalendarV1 = {
                    ['Forever\\001TestGuild\\001Tester'] = {
                        sequence = 1,
                        owned = {
                            ['Tester\\0011'] = {
                                owner = 'Tester', id = '1', rev = 1, kind = 'guild', activity = '',
                                title = 'Guild Meeting', description = '', cancelled = false,
                                when = 2000007200, size = 40,
                                people = { Tester = 'tank' }, statuses = { Tester = 'accepted' },
                                versions = { Tester = 1 },
                            },
                        },
                    },
                },
            },
        }
    ''')
    lua_e2.execute((root / 'ActivityCatalog.lua').read_text(encoding='utf-8'))
    lua_e2.execute((root / 'GroupFinder.lua').read_text(encoding='utf-8'))
    lua_e2.execute((root / 'UIHub.lua').read_text(encoding='utf-8'))
    lua_e2.execute((root / 'GuildPulse.lua').read_text(encoding='utf-8'))
    lua_e2.execute((root / 'GuildEvents.lua').read_text(encoding='utf-8'))
    lua_e2.execute(find_and_click_helper())
    lua_e2.execute('''
        -- Simulate login so GuildEvents connects normally (initial CEVQUERY expected on login)
        for _, f in ipairs(createdFrames) do
            if f.events.PLAYER_LOGIN and f.scripts.OnEvent then
                f.scripts.OnEvent(f, 'PLAYER_LOGIN')
            end
        end
        spies.sendProtocol = {}
        clock = clock + 60 -- past requestSyncOnOpen() 20s cooldown

        local hub = OldKraken.UIHub
        hub:Toggle()
        assert(hub.currentPage == 'pulse')
        local m, snap = OldKraken.GuildPulse:GetLastState()
        assert(m == 'active' and snap.eventsCount == 1, 'real upcoming event must switch Pulse to active mode')

        local activeContainer = hub.pages.pulse.frame.children[2]
        local function findEventRow(frame)
            if frame.eventKey == 'Tester\\0011' and frame.scripts and frame.scripts.OnClick then
                return frame
            end
            for _, ch in ipairs(frame.children or {}) do
                local hit = findEventRow(ch)
                if hit then return hit end
            end
            return nil
        end
        local row = findEventRow(activeContainer)
        assert(row ~= nil, 'Pulse active event row must bind real event key')

        -- Click event row -> opens events page safely, ZERO SendProtocol / CEVQUERY
        row.scripts.OnClick(row)
        assert(hub.currentPage == 'events')
        assert(OldKrakenEventsFrame and OldKrakenEventsFrame:IsShown())
        assert(OldKrakenEventsFrame.creationMode == false)
        assert(#spies.sendProtocol == 0, 'Pulse event row click must not call SendProtocol / requestSyncOnOpen')

        -- Re-open Pulse, hide events, advance past cooldown, click "Календар >" -> still ZERO SendProtocol
        hub:ShowPage('pulse')
        clock = clock + 60
        assert(clickByText(activeContainer, 'Календар >') == 1)
        assert(hub.currentPage == 'events')
        assert(#spies.sendProtocol == 0, 'Pulse calendar link must not call SendProtocol / requestSyncOnOpen')

        -- Control check: normal GuildEvents:Show() after cooldown DOES send CEVQUERY
        clock = clock + 60
        OldKraken.GuildEvents:Show()
        assert(#spies.sendProtocol == 1 and spies.sendProtocol[1].kind == 'CEVQUERY', 'normal Events:Show() must preserve requestSyncOnOpen')
    ''')


def test_active_collapse_history_and_narrow_order_refresh():
    lua = make_lua()
    lua.execute((root / 'UIHub.lua').read_text(encoding='utf-8'))
    lua.execute((root / 'GuildPulse.lua').read_text(encoding='utf-8'))
    lua.execute('''
        local calls = { stats = 0, orders = 0 }
        local state = {
            groups = {},
            lfg = {},
            events = { { key = 'e1', title = 'Raid', when = 1700000100, accepted = 10, size = 20 } },
            orders = {},
            hist = {},
        }
        for i = 1, 18 do
            state.hist[i] = { eventType = 'join', player1 = 'P' .. i, approxTs = 1700000000 + i }
        end
        OldKraken.GroupFinder = {
            GetPulseSummaryCached = function()
                return { groupsCount = #state.groups, lfgCount = #state.lfg, groups = state.groups, lfg = state.lfg }
            end,
        }
        OldKraken.GuildEvents = {
            GetUpcomingCached = function() return #state.events, state.events end,
        }
        OldKraken.WorkshopOrders = {
            GetOpenCountsCached = function()
                calls.orders = calls.orders + 1
                return #state.orders, 0, state.orders
            end,
        }
        OldKraken.GuildStatics = { ListStaticsCached = function() return {} end }
        OldKraken.GuildRoster = {
            GetOnlineMembersCached = function() return 10, 100, {} end,
            GetStatistics = function()
                calls.stats = calls.stats + 1
                return { classes = {}, levels = {} }
            end,
        }
        OldKraken.GuildRosterHistory = { GetEntriesCached = function() return state.hist end }

        local hub = OldKraken.UIHub
        hub:Toggle()
        assert(hub.currentPage == 'pulse')
        local activeContainer = hub.pages.pulse.frame.children[2]
        local groupsCard = activeContainer.children[1]
        local ordersCard = activeContainer.children[2]
        local groupsStrip = activeContainer.children[3]
        local ordersStrip = activeContainer.children[4]
        local histCard = activeContainer.children[5]

        local function countShown(list)
            local n = 0
            for _, ch in ipairs(list or {}) do
                if ch.IsShown and ch:IsShown() then n = n + 1 end
            end
            return n
        end

        -- 1. Both groups & orders empty (event present) -> 2 strips + 448px history (15 rows)
        assert(not groupsCard:IsShown() and groupsStrip:IsShown())
        assert(not ordersCard:IsShown() and ordersStrip:IsShown())
        assert(histCard:IsShown() and histCard.height == 448)
        assert(countShown(histCard.children) >= 15)

        -- WORKSHOP_ITEM_DATA_CHANGED when 0 open orders -> strict no-op
        calls.stats, calls.orders = 0, 0
        OldKraken:Fire('WORKSHOP_ITEM_DATA_CHANGED')
        assert(calls.stats == 0 and calls.orders == 0, 'must no-op when 0 open orders')

        -- 2. Groups empty, orders active -> 1 strip + orders card + 240px history (7 rows)
        state.orders = { { item = 'Loading...', professionName = 'Alchemy', status = 'open', quantity = 1, reward = 10 } }
        OldKraken.GuildPulse:Refresh()
        assert(not groupsCard:IsShown() and groupsStrip:IsShown())
        assert(ordersCard:IsShown() and not ordersStrip:IsShown())
        assert(histCard:IsShown() and histCard.height == 240)

        -- WORKSHOP_ITEM_DATA_CHANGED when openOrders > 0 -> updates order card ONLY, 0 GetStatistics
        calls.stats, calls.orders = 0, 0
        state.orders[1].item = 'Flask of Supreme Power'
        OldKraken:Fire('WORKSHOP_ITEM_DATA_CHANGED')
        assert(calls.orders == 1, 'expected narrow orders refresh')
        assert(calls.stats == 0, 'must not call GetStatistics on item data change')
        local function hasText(frame, target)
            if frame.text == target then return true end
            for _, ch in ipairs(frame.children or {}) do
                if hasText(ch, target) then return true end
            end
            for _, fs in ipairs(frame.fontStrings or {}) do
                if fs.text == target then return true end
            end
            return false
        end
        assert(hasText(ordersCard, 'Flask of Supreme Power'), 'expected updated item name in orders card')

        -- 3. Groups active, orders empty -> groups card + 1 strip + 204px history (6 rows)
        state.orders = {}
        state.groups = { { title = 'Strat', minLevel = 58, maxLevel = 60, owner = 'Noxter', classFile = 'WARRIOR', members = 3, maxSize = 5 } }
        OldKraken.GuildPulse:Refresh()
        assert(groupsCard:IsShown() and not groupsStrip:IsShown())
        assert(not ordersCard:IsShown() and ordersStrip:IsShown())
        assert(histCard:IsShown() and histCard.height == 204)

        -- 4. Both active -> both full cards shown, strips & history hidden
        state.orders = { { item = 'Flask of Supreme Power', professionName = 'Alchemy', status = 'open', quantity = 1, reward = 10 } }
        OldKraken.GuildPulse:Refresh()
        assert(groupsCard:IsShown() and not groupsStrip:IsShown())
        assert(ordersCard:IsShown() and not ordersStrip:IsShown())
        assert(not histCard:IsShown())
    ''')


if __name__ == '__main__':
    test_toc_and_lua51_syntax()
    test_registration_modes_events_geometry_and_navigation()
    test_real_cached_getters_no_mutation()
    test_workshop_orders_changed_event_visibility()
    test_safe_navigation_real_methods()
    test_active_collapse_history_and_narrow_order_refresh()
    print('PASS: test_guild_pulse.py')
