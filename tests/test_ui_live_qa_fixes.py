from pathlib import Path
from lupa.lua51 import LuaRuntime

ROOT = Path(__file__).resolve().parents[1]


def test_icon_gear_tga():
    path = ROOT / 'Media' / 'IconGear.tga'
    assert path.exists(), 'Media/IconGear.tga must exist'
    data = path.read_bytes()
    assert len(data) == 18 + 32 * 32 * 4 + 26, f'Unexpected TGA size: {len(data)}'
    assert list(data[:18]) == [0, 0, 2, 0, 0, 0, 0, 0, 0, 0, 0, 0, 32, 0, 32, 0, 32, 8]
    alpha_values = [data[18 + i * 4 + 3] for i in range(32 * 32)]
    assert any(a > 200 for a in alpha_values) and any(a == 0 for a in alpha_values)


def test_uihub_settings_gear_icon():
    lua = LuaRuntime(unpack_returned_tuples=True)
    lua.execute(r'''
        OldKraken = {name = 'OldKraken',
            _events = {},
            On = function(self, name, fn)
                self._events[name] = self._events[name] or {}
                table.insert(self._events[name], fn)
            end,
            Fire = function(self, name, ...)
                for _, fn in ipairs(self._events[name] or {}) do fn(...) end
            end,
            GetLanguage = function() return 'uk' end,
            UIStyle = {
            Colors = {
                brandGold = {0.88, 0.69, 0.32, 1},
                panelEdge = {0.33, 0.26, 0.14, 0.68},
                button = {0.08, 0.095, 0.125, 1},
                buttonEdge = {0.20, 0.23, 0.29, 0.85},
                sel = {0.102, 0.141, 0.302, 1},
                selEdge = {0.478, 0.541, 0.980, 1},
                white = {1, 1, 1, 1},
                text = {0.93, 0.94, 0.96},
                mutedText = {0.63, 0.67, 0.73},
            },
            EmblemPath = function() return 'OldKrakenEmblem.tga' end,
            Window = function() end, Panel = function() end, Button = function() end,
            Dropdown = function() end, Input = function() end,
        }}
        UIParent = {}
        UISpecialFrames = {}
        SlashCmdList = {}
        function UIDropDownMenu_SetWidth() end
        function UIDropDownMenu_SetText() end
        function UIDropDownMenu_Initialize() end
        local methods = {}
        function methods:SetAlpha(v) self._alpha = v end
        function methods:SetSize(w, h) self.width, self.height = w, h end
        function methods:SetPoint(...) self.point = {...} end
        function methods:SetWidth(v) self.width = v end
        function methods:SetHeight(v) self.height = v end
        function methods:SetJustifyH(v) self.justifyH = v end
        function methods:ClearAllPoints() self.point = nil end
        function methods:SetText(v) self.text = v end
        function methods:SetEnabled(v) self.enabled = v end
        function methods:RegisterEvent(n) self.events[n] = true end
        function methods:SetTextColor(...) self.textColor = {...} end
        function methods:SetColorTexture(...) self.color = {...} end
        function methods:SetVertexColor(...) self.vertexColor = {...} end
        function methods:SetTexture(v) self.texture = v end
        function methods:SetShown(v) self.shown = v and true or false end
        function methods:Show() self.shown = true end
        function methods:Hide() self.shown = false end
        function methods:IsShown() return self.shown == true end
        function methods:SetScript(n, fn) self.scripts[n] = fn end
        function methods:HookScript() end
        function methods:CreateFontString() return CreateFrame() end
        function methods:CreateTexture() return CreateFrame() end
        local meta = {__index = function(_, key)
            if key == 'TitleText' or key == 'CloseButton' or key == 'shortcutIcon' then return nil end
            return methods[key] or function() end
        end}
        function CreateFrame(_, name, parent)
            local f = setmetatable({scripts = {}, events = {}, parent = parent, shown = false}, meta)
            if name then _G[name] = f end
            if name == 'OldKrakenHubFrame' then f.TitleText = CreateFrame() end
            return f
        end
    ''')
    lua.execute((ROOT / 'UIHub.lua').read_text(encoding='utf-8'))
    lua.execute(r'''
        OldKraken:Fire('INITIALIZED')
        local Hub = OldKraken.UIHub
        Hub:RegisterPage('roster', 'Ростер', '01', function(p) return CreateFrame('Frame', nil, p) end)
        Hub:ShowPage('roster')
        local sb = Hub.buttons['settings']
        local hb = Hub.buttons['help']
        local rb = Hub.buttons['roster']
        assert(sb and sb.shortcutIcon, 'settings button must have shortcutIcon')
        assert(sb.shortcutIcon.texture == [[Interface\AddOns\OldKraken\Media\IconGear.tga]])
        assert(sb.shortcut.text == '', 'settings shortcut text must remain empty')
        assert(sb.shortcutIcon.vertexColor[1] == 0.63, 'unselected gear icon must use mutedText')
        assert(hb.shortcut.text == '?' and not hb.shortcutIcon, 'help shortcut must remain ?')
        assert(rb.shortcut.text == '01' and not rb.shortcutIcon, 'roster shortcut must remain 01')

        Hub:ShowPage('settings')
        assert(sb.shortcutIcon.vertexColor[1] == 0.88, 'selected gear icon must use brandGold')
    ''')


def test_guild_statics_ui_fixes():
    lua = LuaRuntime(unpack_returned_tuples=True)
    lua.execute(r'''
        UIParent = {}
        UISpecialFrames = {}
        SlashCmdList = {}
        StaticPopupDialogs = {}
        RAID_CLASS_COLORS = { WARRIOR = { r = 0.78, g = 0.61, b = 0.43 } }
        C_Timer = { NewTicker = function() return { Cancel = function() end } end }
        function UnitName() return 'Noxter', nil end
        function UnitClass() return 'Warrior', 'WARRIOR' end
        function UnitLevel() return 60 end
        function GetTime() return 1000 end
        function GetServerTime() return 1700000000 end
        function GetRealmName() return 'Forever' end
        function GetGuildInfo() return 'Old Kraken' end
        function IsInGuild() return true end
        function GetNormalizedRealmName() return 'Forever' end
        function GetCVar() return 'Forever' end
        function UIDropDownMenu_SetWidth() end
        function UIDropDownMenu_SetText() end
        function UIDropDownMenu_Initialize() end
        function UIDropDownMenu_CreateInfo() return {} end
        function UIDropDownMenu_AddButton() end
        function strsplit(sep, str)
            local out, pos = {}, 1
            while true do
                local s, e = str:find(sep, pos, true)
                if not s then out[#out + 1] = str:sub(pos); break end
                out[#out + 1] = str:sub(pos, s - 1)
                pos = e + 1
            end
            return unpack(out)
        end

        local methods = {}
        function methods:SetAlpha(v) self._alpha = v end
        function methods:SetSize(w, h)
            assert(type(w) == 'number' and type(h) == 'number', 'SetSize requires numbers')
            self.width, self.height = w, h
        end
        function methods:SetWidth(w) self.width = w end
        function methods:SetHeight(h) self.height = h end
        function methods:SetPoint(...) self.points[#self.points + 1] = {...} end
        function methods:SetParent(p) self.parent = p end
        function methods:ClearAllPoints() self.points = {} end
        function methods:SetText(v) self.text = v end
        function methods:GetText() return self.text or '' end
        function methods:SetEnabled(v) self.enabled = v end
        function methods:SetShown(v) self.shown = v and true or false end
        function methods:Show() self.shown = true end
        function methods:Hide() self.shown = false end
        function methods:IsShown() return self.shown == true end
        function methods:SetParent(p)
            if self.parent and self.parent.children then
                for i = #self.parent.children, 1, -1 do
                    if self.parent.children[i] == self then
                        table.remove(self.parent.children, i)
                        break
                    end
                end
            end
            self.parent = p
        end
        function methods:GetChildren() return unpack(self.children) end
        function methods:GetRegions() return unpack(self.regions) end
        function methods:SetScript(n, fn) self.scripts[n] = fn end
        function methods:RegisterEvent() end
        function methods:SetScrollChild(c) self.scrollChild = c end
        function methods:GetFontString() return self.fontString end
        function methods:CreateFontString()
            local fs = CreateFrame('FontString', nil, self)
            return fs
        end
        function methods:CreateTexture()
            local t = CreateFrame('Texture', nil, self)
            self.regions[#self.regions + 1] = t
            return t
        end
        local meta = {__index = function(_, key)
            return methods[key] or function() end
        end}
        function CreateFrame(kind, name, parent, template)
            local f = setmetatable({
                _kind = kind, _template = template, parent = parent,
                points = {}, children = {}, regions = {}, scripts = {}, shown = false,
            }, meta)
            if kind == 'Button' and template == 'UIPanelButtonTemplate' then
                f.fontString = CreateFrame('FontString', nil, f)
            end
            if parent and parent.children then
                parent.children[#parent.children + 1] = f
            end
            if name then _G[name] = f end
            return f
        end

        local rawColors = {
            window = {0.025, 0.035, 0.055, 1},
            header = {0.075, 0.085, 0.11, 1},
            panel = {0.055, 0.07, 0.095, 0.96},
            panelEdge = {0.33, 0.26, 0.14, 0.68},
            button = {0.08, 0.095, 0.125, 1},
            buttonEdge = {0.20, 0.23, 0.29, 0.85},
            primaryButton = {0.20, 0.31, 0.56, 1},
            primaryButtonEdge = {0.33, 0.47, 0.76, 1},
            dangerButton = {0.38, 0.12, 0.13, 1},
            dangerButtonEdge = {0.82, 0.32, 0.30, 1},
            brandGold = {0.88, 0.69, 0.32, 1},
            selEdge = {0.478, 0.541, 0.980, 1},
            text = {0.93, 0.94, 0.96},
            mutedText = {0.63, 0.67, 0.73},
            scrollTrack = {0.035, 0.045, 0.068, 0.9},
            scrollThumb = {0.34, 0.41, 0.56, 0.95},
        }
        local strictColors = setmetatable({}, {
            __index = function(_, k)
                local v = rawColors[k]
                assert(v ~= nil, 'Invalid UIStyle.Colors key: ' .. tostring(k))
                return v
            end
        })
        local pages = {}
        OldKraken = {
            name = 'OldKraken',
            version = '0.5.13-alpha.1',
            On = function() end,
            Fire = function() end,
            UIHub = {
                geometry = { titleHeight = 31, spacing = 16 },
                RegisterPage = function(_, key, title, shortcut, create)
                    pages[key] = create
                end,
            },
            UIStyle = {
                Colors = strictColors,
                Font = function() end,
                Input = function() end,
                Dropdown = function() end,
                Window = function() end,
                ScrollBar = function(s) s.scrollStyled = true end,
                Panel = function(frame, x, y, w, h)
                    assert(type(x) == 'number' and type(y) == 'number' and type(w) == 'number' and type(h) == 'number',
                        'UIStyle.Panel requires numeric x, y, width, height')
                    local tex = frame:CreateTexture()
                    tex:SetSize(w, h)
                end,
                PanelFrame = function(parent, edgeKey)
                    assert(strictColors[edgeKey or 'panelEdge'])
                    return CreateFrame('Frame', nil, parent)
                end,
                Button = function(btn)
                    assert(btn:GetFontString() ~= nil, 'UIStyle.Button requires GetFontString()')
                end,
            },
            GuildStatics = {
                GetPlayerIdentity = function() return 'Noxter' end,
                GetPreferredRole = function() return 'T' end,
                IsPlayerOnline = function() return true end,
                ListStatics = function()
                    return {{
                        id = 's1', name = 'Alpha Raid', rl = 'Noxter', size = 20, style = 'progress',
                        days = {'Ср', 'Чт'}, timeStart = '20:00', timeEnd = '23:00', loot = 'MS > OS',
                        open = true, needs = { T = 1, H = 0, D = 2 }, desc = 'Test desc',
                        roster = {{ name = 'Noxter', classFile = 'WARRIOR', role = 'T' }},
                    }}
                end,
                GetStatic = function(_, id)
                    return id == 's1' and {
                        id = 's1', name = 'Alpha Raid', rl = 'Noxter', size = 20, style = 'progress',
                        days = {'Ср', 'Чт'}, timeStart = '20:00', timeEnd = '23:00', loot = 'MS > OS',
                        open = true, needs = { T = 1, H = 0, D = 2 }, desc = 'Test desc',
                        roster = {{ name = 'Noxter', classFile = 'WARRIOR', role = 'T' }},
                    } or nil
                end,
                GetMyApplications = function()
                    return {{ id = 'a1', staticId = 's1', staticName = 'Alpha Raid', applicant = 'Noxter', role = 'T', status = 'pending' }}
                end,
                GetPendingInboxCount = function() return 1 end,
                GetInboxForStatic = function()
                    return {{ id = 'a1', applicant = 'Гість', classFile = 'WARRIOR', role = 'D', attendance = 'full', note = 'hi', status = 'pending' }}
                end,
                GetAnnounceCooldownRemaining = function() return 0 end,
                IsInRoster = function() return false end,
                GetMyAppFor = function() return nil end,
                TrimUtf8 = function(_, s) return s end,
                BuildArmoryUrl = function(_, n) return 'https://example.com/' .. tostring(n) end,
                RequestSync = function() end,
            },
        }
        _G.GetPages = function() return pages end
    ''')
    lua.execute((ROOT / 'GuildStaticsUI.lua').read_text(encoding='utf-8'))
    lua.execute(r'''
        local create = GetPages()['statics']
        assert(create, 'statics page must be registered')
        local pageFrame = create(CreateFrame('Frame'))
        assert(OldKrakenStaticsScroll ~= nil, 'OldKrakenStaticsScroll must exist')
        assert(OldKrakenStaticsScroll.scrollStyled, 'ScrollBar must be styled')
        local topPoint = OldKrakenStaticsScroll.points[1]
        assert(topPoint[5] <= -45, 'Scroll must be positioned below title + divider: ' .. tostring(topPoint[5]))

        -- Render details view as well
        OldKraken.GuildStatics:OpenStaticDetails('s1')

        -- Also exercise author view (via "+ Новий статик" button)
        OldKraken.GuildStatics:OpenStaticDetails('s1')
        local function findButtonByText(f, text)
            if f._kind == 'Button' and f.text == text then return f end
            for _, ch in ipairs(f.children or {}) do
                local found = findButtonByText(ch, text)
                if found then return found end
            end
        end
        local backBtn = findButtonByText(pageFrame, '← До вітрини')
        assert(backBtn and backBtn.scripts.OnClick, 'backBtn must exist in details view')
        backBtn.scripts.OnClick(backBtn)
        local newBtn = findButtonByText(pageFrame, '+ Новий статик')
        assert(newBtn and newBtn.scripts.OnClick, 'newBtn must exist in browse view')
        newBtn.scripts.OnClick(newBtn)
    ''')


def test_guild_statics_ui_followups():
    lua = LuaRuntime(unpack_returned_tuples=True)
    lua.execute(r'''
        UIParent = {}
        UISpecialFrames = {}
        SlashCmdList = {}
        StaticPopupDialogs = {}
        RAID_CLASS_COLORS = {
            WARRIOR = { r = 0.78, g = 0.61, b = 0.43 },
            MAGE = { r = 0.25, g = 0.78, b = 0.92 },
        }
        C_Timer = { NewTicker = function() return { Cancel = function() end } end }
        local shiftDown = false
        function IsShiftKeyDown() return shiftDown end
        function _SetShiftDown(v) shiftDown = v end
        function UnitName() return 'Noxter', nil end
        function UnitClass() return 'Mage', 'MAGE' end
        function UnitLevel() return 60 end
        function GetTime() return 1000 end
        function GetServerTime() return 1700000000 end
        function GetRealmName() return 'Forever' end
        function GetGuildInfo() return 'Old Kraken' end
        function IsInGuild() return true end
        function GetNormalizedRealmName() return 'Forever' end
        function GetCVar() return 'Forever' end
        function UIDropDownMenu_SetWidth() end
        function UIDropDownMenu_SetText() end
        function UIDropDownMenu_Initialize() end
        function UIDropDownMenu_CreateInfo() return {} end
        function UIDropDownMenu_AddButton() end

        local methods = {}
        function methods:SetAlpha(v) self._alpha = v end
        function methods:SetSize(w, h) self.width, self.height = w, h end
        function methods:SetWidth(w) self.width = w end
        function methods:SetHeight(h) self.height = h end
        function methods:SetPoint(...) self.points[#self.points + 1] = {...} end
        function methods:SetParent(p) self.parent = p end
        function methods:ClearAllPoints() self.points = {} end
        function methods:SetText(v) self.text = v end
        function methods:GetText() return self.text or '' end
        function methods:SetEnabled(v) self.enabled = v end
        function methods:SetShown(v) self.shown = v and true or false end
        function methods:Show() self.shown = true end
        function methods:Hide() self.shown = false end
        function methods:IsShown() return self.shown == true end
        function methods:SetParent(p)
            if self.parent and self.parent.children then
                for i = #self.parent.children, 1, -1 do
                    if self.parent.children[i] == self then
                        table.remove(self.parent.children, i)
                        break
                    end
                end
            end
            self.parent = p
        end
        function methods:GetChildren() return unpack(self.children) end
        function methods:GetRegions() return unpack(self.regions) end
        function methods:SetScript(n, fn) self.scripts[n] = fn end
        function methods:RegisterEvent() end
        function methods:SetScrollChild(c) self.scrollChild = c end
        function methods:GetFontString() return self.fontString end
        function methods:CreateFontString()
            local fs = CreateFrame('FontString', nil, self)
            self.fontStrings[#self.fontStrings + 1] = fs
            return fs
        end
        function methods:CreateTexture()
            local t = CreateFrame('Texture', nil, self)
            self.regions[#self.regions + 1] = t
            return t
        end
        local meta = {__index = function(_, key)
            return methods[key] or function() end
        end}
        function CreateFrame(kind, name, parent, template)
            local f = setmetatable({
                _kind = kind, _template = template, parent = parent,
                points = {}, children = {}, regions = {}, fontStrings = {}, scripts = {}, shown = false,
            }, meta)
            if kind == 'Button' and template == 'UIPanelButtonTemplate' then
                f.fontString = CreateFrame('FontString', nil, f)
            end
            if parent and parent.children then
                parent.children[#parent.children + 1] = f
            end
            if name then _G[name] = f end
            return f
        end

        local rawColors = {
            window = {0.025, 0.035, 0.055, 1},
            header = {0.075, 0.085, 0.11, 1},
            panel = {0.055, 0.07, 0.095, 0.96},
            panelEdge = {0.33, 0.26, 0.14, 0.68},
            button = {0.08, 0.095, 0.125, 1},
            buttonEdge = {0.20, 0.23, 0.29, 0.85},
            primaryButton = {0.20, 0.31, 0.56, 1},
            primaryButtonEdge = {0.33, 0.47, 0.76, 1},
            dangerButton = {0.38, 0.12, 0.13, 1},
            dangerButtonEdge = {0.82, 0.32, 0.30, 1},
            brandGold = {0.88, 0.69, 0.32, 1},
            selEdge = {0.478, 0.541, 0.980, 1},
            text = {0.93, 0.94, 0.96},
            mutedText = {0.63, 0.67, 0.73},
            scrollTrack = {0.035, 0.045, 0.068, 0.9},
            scrollThumb = {0.34, 0.41, 0.56, 0.95},
        }
        local pages = {}
        local savedStatic = {
            id = 's1', name = 'Alpha Raid', rl = 'Noxter', size = 20, style = 'progress',
            days = {'Ср', 'Чт'}, timeStart = '20:00', timeEnd = '23:00', loot = 'MS > OS',
            open = true, needs = { T = 1, H = 2, D = 5 }, desc = 'Test desc',
            roster = {{ name = 'Noxter', classFile = 'MAGE', role = 'T' }},
        }
        local panelCalls = {}
        OldKraken = {
            name = 'OldKraken',
            version = '0.5.13-alpha.1',
            On = function() end,
            Fire = function() end,
            GroupFinder = {
                PreferredRole = function() return 'tank' end,
            },
            GuildRosterAlts = {
                GetOwnCharacters = function()
                    return {
                        { name = 'Noxter', level = 60, classFile = 'MAGE', isMain = true },
                        { name = 'NoxterAlt', level = 60, classFile = 'PRIEST', isMain = false },
                    }
                end,
            },
            UIHub = {
                geometry = { titleHeight = 31, spacing = 16 },
                RegisterPage = function(_, key, title, shortcut, create)
                    pages[key] = create
                end,
            },
            UIStyle = {
                Colors = rawColors,
                Font = function() end, Input = function() end, Dropdown = function() end,
                Window = function() end, ScrollBar = function() end,
                Panel = function(frame, x, y, w, h)
                    panelCalls[frame] = (panelCalls[frame] or 0) + 1
                    local tex = frame:CreateTexture()
                    tex:SetSize(w, h)
                end,
                PanelFrame = function(parent) return CreateFrame('Frame', nil, parent) end,
                Button = function() end,
            },
            GuildStatics = {
                GetPlayerIdentity = function() return 'Noxter' end,
                GetPreferredRole = function() return 'T' end,
                IsPlayerOnline = function() return true end,
                ListStatics = function() return { savedStatic } end,
                GetStatic = function(_, id) return id == 's1' and savedStatic or nil end,
                GetMyApplications = function() return {} end,
                GetPendingInboxCount = function() return 0 end,
                GetInboxForStatic = function() return {} end,
                GetAnnounceCooldownRemaining = function() return 0 end,
                IsInRoster = function(_, _, name) return name == 'Noxter' end,
                GetMyAppFor = function() return nil end,
                TrimUtf8 = function(_, s) return s end,
                BuildArmoryUrl = function(_, n) return 'https://example.com/' .. tostring(n) end,
                RequestSync = function() end,
                SaveStatic = function(_, draft)
                    _G._LAST_SAVED = draft
                    return savedStatic
                end,
            },
        }
        _G.GetPages = function() return pages end
        _G.PanelCalls = panelCalls
    ''')
    lua.execute((ROOT / 'GuildStaticsUI.lua').read_text(encoding='utf-8'))
    lua.execute(r'''
        local function walk(f, fn)
            if fn(f) then return f end
            for _, ch in ipairs(f.children or {}) do
                local res = walk(ch, fn)
                if res then return res end
            end
        end
        local function findAll(f, pred, out)
            out = out or {}
            if pred(f) then out[#out + 1] = f end
            for _, ch in ipairs(f.children or {}) do
                findAll(ch, pred, out)
            end
            return out
        end
        local function findButtonByText(f, text)
            return walk(f, function(n) return n._kind == 'Button' and n.text == text end)
        end
        local function hasFontStringText(f, exact)
            for _, fs in ipairs(f.fontStrings or {}) do
                if fs.text == exact then return true end
            end
            for _, ch in ipairs(f.children or {}) do
                if hasFontStringText(ch, exact) then return true end
            end
            return false
        end

        local pageFrame = GetPages()['statics'](CreateFrame('Frame'))
        local scrollChild = OldKrakenStaticsScroll.scrollChild

        -- 1. Create new static: RL auto-added with UnitClass 2nd return ('MAGE') and PreferredRole ('T')
        local newBtn = findButtonByText(pageFrame, '+ Новий статик')
        assert(newBtn)
        newBtn.scripts.OnClick(newBtn)

        assert(scrollChild.height >= 580, 'scrollChild height must include rosterPanelH after rebuild: ' .. tostring(scrollChild.height))

        -- Verify RL card exists with role cycle button and needs = {T=0, H=2, D=5}
        local plusBtns = findAll(scrollChild, function(n) return n._kind == 'Button' and n.text == '+' end)
        local minusBtns = findAll(scrollChild, function(n) return n._kind == 'Button' and n.text == '-' end)
        assert(#plusBtns == 3 and #minusBtns == 3, 'Expected 3 role stepper pairs')

        local function readNeeds()
            local vals = {}
            for i = 1, 3 do
                local rBox = plusBtns[i].parent
                vals[i] = tonumber(rBox.fontStrings[2].text)
            end
            return vals[1], vals[2], vals[3]
        end

        local t, h, d = readNeeds()
        assert(t == 0 and h == 2 and d == 5, string.format('Expected initial needs 0/2/5, got %s/%s/%s', tostring(t), tostring(h), tostring(d)))

        -- Cycle RL role T -> H -> D -> T and verify needs sync
        local roleCycleBtn = findButtonByText(scrollChild, 'Танк')
        assert(roleCycleBtn, 'RL role cycle button must exist')
        roleCycleBtn.scripts.OnClick(roleCycleBtn)
        t, h, d = readNeeds()
        assert(t == 1 and h == 1 and d == 5, string.format('After T->H expected 1/1/5, got %s/%s/%s', tostring(t), tostring(h), tostring(d)))

        roleCycleBtn = findButtonByText(scrollChild, 'Лікар')
        assert(roleCycleBtn)
        roleCycleBtn.scripts.OnClick(roleCycleBtn)
        t, h, d = readNeeds()
        assert(t == 1 and h == 2 and d == 4, string.format('After H->D expected 1/2/4, got %s/%s/%s', tostring(t), tostring(h), tostring(d)))

        roleCycleBtn = findButtonByText(scrollChild, 'DPS')
        assert(roleCycleBtn)
        roleCycleBtn.scripts.OnClick(roleCycleBtn)
        t, h, d = readNeeds()
        assert(t == 0 and h == 2 and d == 5, string.format('After D->T expected 0/2/5, got %s/%s/%s', tostring(t), tostring(h), tostring(d)))

        -- Verify no UIStyle.Panel calls accumulated on rosterPanel itself
        local rosterPanel = walk(scrollChild, function(n) return hasFontStringText(n, 'Склад статика') and n.parent == scrollChild end)
        assert(rosterPanel and (PanelCalls[rosterPanel] or 0) == 0, 'rosterPanel must not accumulate UIStyle.Panel textures')

        -- Shift+Click +/- steps by 5 and clamps to draft.size (20)
        _SetShiftDown(true)
        plusBtns[1].scripts.OnClick(plusBtns[1])
        t, h, d = readNeeds()
        assert(t == 5, 'Shift+Click + must add 5, got ' .. tostring(t))
        for _ = 1, 5 do plusBtns[1].scripts.OnClick(plusBtns[1]) end
        t, h, d = readNeeds()
        assert(t + h + d == 20 and t == 13, 'Shift+Click + must clamp sum to draft.size=20')
        minusBtns[1].scripts.OnClick(minusBtns[1])
        t, h, d = readNeeds()
        assert(t == 8, 'Shift+Click - must subtract 5, got ' .. tostring(t))
        _SetShiftDown(false)

        -- Remove RL self from roster -> restores 1 to T, roster becomes 0/20
        local xBtn = findButtonByText(rosterPanel, '×')
        assert(xBtn)
        xBtn.scripts.OnClick(xBtn)
        t, h, d = readNeeds()
        assert(t == 9, 'Removing RL from roster must restore +1 to T')

        -- Save new static with RL re-entered? Create fresh to verify UnitClass classFile='MAGE' on SaveStatic
        local backBtn = findButtonByText(pageFrame, '← До вітрини')
        assert(backBtn)
        backBtn.scripts.OnClick(backBtn)
        newBtn = findButtonByText(pageFrame, '+ Новий статик')
        assert(newBtn)
        newBtn.scripts.OnClick(newBtn)
        local nameBox = walk(scrollChild, function(n) return n._kind == 'EditBox' end)
        nameBox.text = 'My New Static'
        nameBox.scripts.OnTextChanged(nameBox)
        local saveNewBtn = findButtonByText(scrollChild, 'Створити й опублікувати')
        assert(saveNewBtn)
        saveNewBtn.scripts.OnClick(saveNewBtn)
        assert(_LAST_SAVED and _LAST_SAVED.roster and #_LAST_SAVED.roster == 1)
        assert(_LAST_SAVED.roster[1].classFile == 'MAGE', 'classFile must come from 2nd return of UnitClass, got ' .. tostring(_LAST_SAVED.roster[1].classFile))
        assert(_LAST_SAVED.roster[1].role == 'T')

        -- 2. Edit existing static: dirty blocks Announce, Save re-enables on clean state
        local editBtn = findButtonByText(pageFrame, 'Керувати')
        assert(editBtn)
        editBtn.scripts.OnClick(editBtn)
        local annBtn = findButtonByText(scrollChild, 'Анонс у гі-чат')
        assert(annBtn and annBtn.enabled == true, 'Announce must be enabled when clean and open')
        local editPlus = findAll(scrollChild, function(n) return n._kind == 'Button' and n.text == '+' end)
        editPlus[1].scripts.OnClick(editPlus[1])
        assert(annBtn.enabled == false, 'Announce must be disabled when dirty')
        local saveEditBtn = findButtonByText(scrollChild, 'Зберегти зміни')
        assert(saveEditBtn and saveEditBtn.enabled == true)
        saveEditBtn.scripts.OnClick(saveEditBtn)
        -- Re-open edit after save -> clean again, announce enabled
        editBtn = findButtonByText(pageFrame, 'Керувати')
        editBtn.scripts.OnClick(editBtn)
        annBtn = findButtonByText(scrollChild, 'Анонс у гі-чат')
        assert(annBtn and annBtn.enabled == true, 'Announce must be enabled after saving')

        -- 3. Deep-link own static opens details + charMenu updates submit button + back button works
        OldKraken.GuildStatics:OpenStaticDetails('s1')
        local submitBtn = findButtonByText(scrollChild, 'Ви вже в складі')
        assert(submitBtn and submitBtn.enabled == false, 'Own static deep-link must open details with Noxter in roster')
        local altOpt = walk(scrollChild, function(n) return n._kind == 'Button' and hasFontStringText(n, 'NoxterAlt (60 PRIEST · Альт)') end)
        assert(altOpt, 'charMenu option for alt must exist')
        altOpt.scripts.OnClick(altOpt)
        assert(submitBtn.text == 'Подати заявку' and submitBtn.enabled == true, 'Selecting alt must enable submitBtn')
        local detailsBack = findButtonByText(pageFrame, '← До вітрини')
        assert(detailsBack)
        detailsBack.scripts.OnClick(detailsBack)
        assert(findButtonByText(pageFrame, '+ Новий статик') ~= nil, 'Back from details must return to browse')
    ''')


def test_roster_search_clear_button():
    lua = LuaRuntime(unpack_returned_tuples=True)
    lua.execute(r'''
        UIParent = {}
        UISpecialFrames = {}
        SlashCmdList = {}
        RAID_CLASS_COLORS = { WARRIOR = { r = 0.78, g = 0.61, b = 0.43 } }
        function GetRealmName() return 'Forever' end
        function GetGuildInfo() return 'Old Kraken' end
        function IsInGuild() return true end
        function UnitName() return 'Noxter', nil end
        function GetNormalizedRealmName() return 'Forever' end
        function GetCVar() return 'Forever' end
        function GetNumGuildMembers() return 0 end
        function GuildRoster() end
        function UIDropDownMenu_SetWidth() end
        function UIDropDownMenu_JustifyText() end
        function UIDropDownMenu_SetText() end
        function UIDropDownMenu_Initialize() end
        function UIDropDownMenu_CreateInfo() return {} end
        function UIDropDownMenu_AddButton() end

        local fireOnTextChangedInSetText = false
        function SetFireOnTextChanged(v) fireOnTextChangedInSetText = v end

        local methods = {}
        function methods:SetAlpha(v) self._alpha = v end
        function methods:SetSize(w, h) self.width, self.height = w, h end
        function methods:SetWidth(w) self.width = w end
        function methods:SetHeight(h) self.height = h end
        function methods:SetPoint(...) self.point = {...} end
        function methods:ClearAllPoints() self.point = nil end
        function methods:SetTextInsets(...) self.insets = {...} end
        function methods:SetText(v)
            self.text = v
            if fireOnTextChangedInSetText and self.scripts.OnTextChanged then
                self.scripts.OnTextChanged(self)
            end
        end
        function methods:GetText() return self.text or '' end
        function methods:SetShown(v) self.shown = v and true or false end
        function methods:Show() self.shown = true end
        function methods:Hide() self.shown = false end
        function methods:IsShown() return self.shown == true end
        function methods:HasFocus() return false end
        function methods:SetScript(n, fn) self.scripts[n] = fn end
        function methods:RegisterEvent() end
        function methods:CreateFontString() return CreateFrame() end
        function methods:CreateTexture() return CreateFrame() end
        local meta = {__index = function(_, key)
            return methods[key] or function() end
        end}
        function CreateFrame(kind, name, parent)
            local f = setmetatable({_kind = kind, parent = parent, scripts = {}, shown = false}, meta)
            if name then _G[name] = f end
            return f
        end

        OldKraken = {
            name = 'OldKraken',
            version = '0.5.13-alpha.1',
            On = function() end,
            Fire = function() end,
            UIStyle = {
                Colors = {
                    brandGold = {0.88, 0.69, 0.32, 1},
                    panelEdge = {0.33, 0.26, 0.14, 0.68},
                    button = {0.08, 0.095, 0.125, 1},
                    buttonEdge = {0.20, 0.23, 0.29, 0.85},
                    text = {0.93, 0.94, 0.96},
                    mutedText = {0.63, 0.67, 0.73},
                },
                Window = function() end, Panel = function() end, Button = function() end,
                Dropdown = function() end, Input = function() end, Font = function() end,
                ScrollBar = function() end, PanelFrame = function(p) return CreateFrame('Frame', nil, p) end,
                EmblemPath = function() return 'emblem' end,
            },
        }
        OldKrakenDB = {
            schemaVersion = 5,
            settings = {
                roster = { status = 'online', class = 'WARRIOR', sort = 'name', ascending = false, search = 'Thrall' }
            }
        }
    ''')
    lua.execute((ROOT / 'Database.lua').read_text(encoding='utf-8'))
    lua.execute((ROOT / 'UIHub.lua').read_text(encoding='utf-8'))
    lua.execute((ROOT / 'GuildRoster.lua').read_text(encoding='utf-8'))
    lua.execute(r'''
        OldKraken.Database.Initialize()
        local renderCount = 0
        local origRender = OldKraken.GuildRoster.Render
        OldKraken.GuildRoster.Render = function(self, ...)
            renderCount = renderCount + 1
            return origRender(self, ...)
        end

        local frame = OldKraken.UIHub:ShowPage('roster')
        assert(frame and frame.searchBox == OldKrakenRosterSearchBox)
        assert(frame.searchClearButton ~= nil, 'searchClearButton must exist')
        assert(frame.searchBox.insets[2] == 26, 'right text inset must reserve space for clear button')
        assert(frame.searchClearButton:IsShown(), 'clear button must be visible when search is non-empty')
        assert(not frame.searchHint:IsShown(), 'searchHint must be hidden when search is non-empty')

        -- Case 1: SetText fires OnTextChanged synchronously (real WoW client)
        SetFireOnTextChanged(true)
        renderCount = 0
        frame.searchClearButton.scripts.OnClick(frame.searchClearButton)
        assert(renderCount == 1, 'Expected single Render call, got ' .. tostring(renderCount))
        assert(OldKraken.DB.settings.roster.search == '', 'search must be cleared')
        assert(OldKrakenRosterSearchBox:GetText() == '', 'searchBox text must be cleared')
        assert(not frame.searchClearButton:IsShown(), 'clear button must hide after clear')
        assert(frame.searchHint:IsShown(), 'searchHint must show after clear')
        assert(OldKraken.DB.settings.roster.status == 'online', 'status filter must be preserved')
        assert(OldKraken.DB.settings.roster.class == 'WARRIOR', 'class filter must be preserved')
        assert(OldKraken.DB.settings.roster.sort == 'name', 'sort must be preserved')
        assert(OldKraken.DB.settings.roster.ascending == false, 'ascending must be preserved')

        -- Typing shows clear button again, and Case 2: SetText does not fire OnTextChanged
        frame.searchBox.text = 'Jaina'
        frame.searchBox.scripts.OnTextChanged(frame.searchBox)
        assert(frame.searchClearButton:IsShown(), 'clear button must show on non-empty input')
        SetFireOnTextChanged(false)
        renderCount = 0
        frame.searchClearButton.scripts.OnClick(frame.searchClearButton)
        assert(renderCount == 1, 'Expected single Render call in mock, got ' .. tostring(renderCount))
        assert(OldKraken.DB.settings.roster.search == '')
        assert(not frame.searchClearButton:IsShown())
    ''')


def test_statics_reserve_role_needs_ui_r3():
    lua = LuaRuntime(unpack_returned_tuples=True)
    lua.execute(r'''
        UIParent = {}
        UISpecialFrames = {}
        SlashCmdList = {}
        StaticPopupDialogs = {}
        RAID_CLASS_COLORS = {
            WARRIOR = { r = 0.78, g = 0.61, b = 0.43 },
            MAGE = { r = 0.25, g = 0.78, b = 0.92 },
            PRIEST = { r = 1.0, g = 1.0, b = 1.0 },
        }
        C_Timer = { NewTicker = function() return { Cancel = function() end } end }
        function IsShiftKeyDown() return false end
        function UnitName() return 'Noxter', nil end
        function UnitClass() return 'Warrior', 'WARRIOR' end
        function UnitLevel() return 60 end
        function GetTime() return 1000 end
        function GetServerTime() return 1700000000 end
        function GetRealmName() return 'Forever' end
        function GetGuildInfo() return 'Old Kraken' end
        function IsInGuild() return true end
        function GetNormalizedRealmName() return 'Forever' end
        function GetCVar() return 'Forever' end
        function UIDropDownMenu_SetWidth() end
        function UIDropDownMenu_SetText() end
        function UIDropDownMenu_Initialize() end
        function UIDropDownMenu_CreateInfo() return {} end
        function UIDropDownMenu_AddButton() end

        local methods = {}
        function methods:SetAlpha(v) self._alpha = v end
        function methods:SetSize(w, h) self.width, self.height = w, h end
        function methods:SetWidth(w) self.width = w end
        function methods:SetHeight(h) self.height = h end
        function methods:SetPoint(...) self.points[#self.points + 1] = {...} end
        function methods:SetParent(p)
            if self.parent and self.parent.children then
                for i = #self.parent.children, 1, -1 do
                    if self.parent.children[i] == self then
                        table.remove(self.parent.children, i)
                        break
                    end
                end
            end
            self.parent = p
        end
        function methods:ClearAllPoints() self.points = {} end
        function methods:SetText(v) self.text = v end
        function methods:GetText() return self.text or '' end
        function methods:SetEnabled(v) self.enabled = v end
        function methods:Enable() self.enabled = true end
        function methods:Disable() self.enabled = false end
        function methods:SetScript(ev, fn) self.scripts[ev] = fn end
        function methods:GetScript(ev) return self.scripts[ev] end
        function methods:Show() self.shown = true end
        function methods:Hide() self.shown = false end
        function methods:IsShown() return self.shown ~= false end
        function methods:SetScrollChild(ch) self.scrollChild = ch end
        function methods:GetFontString() return self.fontString end
        function methods:GetStringHeight() return 20 end
        function methods:CreateTexture()
            local t = CreateFrame('Texture', nil, self)
            return t
        end
        function methods:CreateFontString()
            local fs = CreateFrame('FontString', nil, self)
            self.fontStrings[#self.fontStrings + 1] = fs
            return fs
        end
        local meta = { __index = function(_, key)
            return methods[key] or function() end
        end }
        function CreateFrame(kind, name, parent, template)
            local f = setmetatable({
                _kind = kind, _name = name, _template = template, parent = parent,
                children = {}, fontStrings = {}, points = {}, scripts = {},
                shown = true, enabled = true,
            }, meta)
            if kind == 'Button' then
                f.fontString = f:CreateFontString()
            end
            if parent and parent.children then
                parent.children[#parent.children + 1] = f
            end
            if name then _G[name] = f end
            return f
        end

        local pages = {}
        local listeners = {}
        local savedStatic = {
            id = 's1', name = 'Alpha Raid', rl = 'Noxter', size = 20, style = 'progress',
            days = {'Ср', 'Чт'}, timeStart = '20:00', timeEnd = '23:00', loot = 'MS > OS',
            open = true, needs = { T = 1, H = 2, D = 3 }, desc = 'Test desc',
            roster = {
                { name = 'Noxter', classFile = 'WARRIOR', role = 'T' },
                { name = 'Healer1', classFile = 'PRIEST', role = 'H' },
            },
        }
        OldKraken = {
            name = 'OldKraken',
            version = '0.5.15-alpha.1',
            DB = { settings = { staticsPreferredRole = 'T' } },
            On = function(_, ev, fn)
                listeners[ev] = listeners[ev] or {}
                listeners[ev][#listeners[ev] + 1] = fn
            end,
            Fire = function(_, ev, ...)
                for _, fn in ipairs(listeners[ev] or {}) do fn(...) end
            end,
            UIHub = {
                RegisterPage = function(_, key, _, _, fn) pages[key] = fn end,
            },
            GroupFinder = {
                PreferredRole = function() return 'tank' end,
            },
            UIStyle = {
                Colors = {
                    bg = {0,0,0}, panel = {0,0,0}, panelEdge = {0,0,0}, text = {1,1,1},
                    mutedText = {0.5,0.5,0.5}, brandGold = {0.88,0.69,0.32},
                    primaryBtn = {0.2,0.3,0.5}, primaryButton = {0.2,0.3,0.5},
                    primaryButtonEdge = {0.33,0.47,0.76,1},
                    dangerButton = {0.38,0.12,0.13,1}, dangerButtonEdge = {0.82,0.32,0.30,1},
                    selEdge = {0.4,0.5,0.9},
                    online = {0.2,0.8,0.2}, offline = {0.5,0.5,0.5},
                    danger = {0.8,0.2,0.2}, border = {0.2,0.25,0.35},
                },
                Panel = function() end,
                StyleScrollBar = function() end,
                Input = function() end,
                MakeRoleIcon = function(parent, _, w, h)
                    local tex = parent:CreateTexture()
                    tex:SetSize(w, h)
                    return tex
                end,
                PanelFrame = function(parent) return CreateFrame('Frame', nil, parent) end,
                Button = function() end,
            },
            GuildStatics = {
                GetPlayerIdentity = function() return 'Noxter' end,
                GetPreferredRole = function() return 'T' end,
                IsPlayerOnline = function() return true end,
                ListStatics = function() return { savedStatic } end,
                GetStatic = function(_, id) return id == 's1' and savedStatic or nil end,
                GetMyApplications = function() return {} end,
                GetPendingInboxCount = function() return 0 end,
                GetInboxForStatic = function() return {} end,
                GetAnnounceCooldownRemaining = function() return 0 end,
                IsInRoster = function(_, _, name) return name == 'Noxter' or name == 'Healer1' end,
                GetMyAppFor = function() return nil end,
                TrimUtf8 = function(_, s) return s end,
                BuildArmoryUrl = function(_, n) return 'https://example.com/' .. tostring(n) end,
                RequestSync = function() end,
                SetRosterMemberReserve = function(_, id, memberName, inReserve)
                    if id ~= 's1' then return false end
                    for _, m in ipairs(savedStatic.roster) do
                        if m.name == memberName then
                            local want = (inReserve == true)
                            local was = (m.reserve == true)
                            if was == want then return true end
                            m.reserve = want and true or nil
                            if want then
                                savedStatic.needs[m.role] = savedStatic.needs[m.role] + 1
                            else
                                savedStatic.needs[m.role] = math.max(0, savedStatic.needs[m.role] - 1)
                            end
                            OldKraken:Fire('GUILD_STATICS_CHANGED')
                            return true
                        end
                    end
                    return false
                end,
                SaveStatic = function(_, draft)
                    _G._LAST_SAVED = draft
                    return savedStatic
                end,
            },
        }
        _G.GetPages = function() return pages end
    ''')
    lua.execute((ROOT / 'GuildStaticsUI.lua').read_text(encoding='utf-8'))
    lua.execute(r'''
        local function walk(f, fn)
            if fn(f) then return f end
            for _, ch in ipairs(f.children or {}) do
                local res = walk(ch, fn)
                if res then return res end
            end
        end
        local function findAll(f, pred, out)
            out = out or {}
            if pred(f) then out[#out + 1] = f end
            for _, ch in ipairs(f.children or {}) do
                findAll(ch, pred, out)
            end
            return out
        end
        local function findButtonByText(f, text)
            return walk(f, function(n) return n._kind == 'Button' and n.text == text end)
        end
        local function readNeeds(scrollChild)
            local plusBtns = findAll(scrollChild, function(n) return n._kind == 'Button' and n.text == '+' end)
            assert(#plusBtns == 3, 'Expected 3 role stepper pairs')
            local vals = {}
            for i = 1, 3 do
                vals[i] = tonumber(plusBtns[i].parent.fontStrings[2].text)
            end
            return vals[1], vals[2], vals[3]
        end

        local pageFrame = GetPages()['statics'](CreateFrame('Frame'))
        local scrollChild = OldKrakenStaticsScroll.scrollChild

        -- 1. New-static draft UI path: RL starts in main with role T -> needs = 0/2/5
        local newBtn = findButtonByText(pageFrame, '+ Новий статик')
        assert(newBtn)
        newBtn.scripts.OnClick(newBtn)
        local t, h, d = readNeeds(scrollChild)
        assert(t == 0 and h == 2 and d == 5, 'Expected initial draft needs 0/2/5')

        -- Toggle RL main -> reserve: needs.T increments to 1
        local toRes = findButtonByText(scrollChild, 'Р')
        assert(toRes)
        toRes.scripts.OnClick(toRes)
        t, h, d = readNeeds(scrollChild)
        assert(t == 1 and h == 2 and d == 5, 'Expected 1/2/5 after draft main->reserve, got ' .. t .. '/' .. h .. '/' .. d)

        -- Toggle RL reserve -> main: needs.T decrements back to 0
        local toMain = findButtonByText(scrollChild, 'Р')
        assert(toMain)
        toMain.scripts.OnClick(toMain)
        t, h, d = readNeeds(scrollChild)
        assert(t == 0 and h == 2 and d == 5, 'Expected 0/2/5 after draft reserve->main, got ' .. t .. '/' .. h .. '/' .. d)

        -- Repeated toggle back to reserve, then decrement T stepper to 0 while in reserve,
        -- then move back to main -> zero-floor must keep T == 0
        toRes = findButtonByText(scrollChild, 'Р')
        toRes.scripts.OnClick(toRes)
        t, h, d = readNeeds(scrollChild)
        assert(t == 1)
        local minusBtns = findAll(scrollChild, function(n) return n._kind == 'Button' and n.text == '-' end)
        minusBtns[1].scripts.OnClick(minusBtns[1])
        t, h, d = readNeeds(scrollChild)
        assert(t == 0)
        toMain = findButtonByText(scrollChild, 'Р')
        toMain.scripts.OnClick(toMain)
        t, h, d = readNeeds(scrollChild)
        assert(t == 0 and h == 2 and d == 5, 'Zero floor in draft UI failed: ' .. t)

        -- Save draft and verify persisted draft.needs matches
        toRes = findButtonByText(scrollChild, 'Р')
        toRes.scripts.OnClick(toRes)
        local saveBtn = findButtonByText(scrollChild, 'Створити й опублікувати')
        saveBtn.scripts.OnClick(saveBtn)
        assert(_G._LAST_SAVED.needs.T == 1 and _G._LAST_SAVED.needs.H == 2 and _G._LAST_SAVED.needs.D == 5)

        -- 2. Existing-static edit UI path: no double adjustment when GUILD_STATICS_CHANGED + refreshUI run
        local editBtn = findButtonByText(scrollChild, 'Керувати')
        assert(editBtn, 'Expected Керувати button on browse card')
        editBtn.scripts.OnClick(editBtn)
        t, h, d = readNeeds(scrollChild)
        assert(t == 1 and h == 2 and d == 3, 'Expected existing static needs 1/2/3')

        local resBtns = findAll(scrollChild, function(n) return n._kind == 'Button' and n.text == 'Р' end)
        assert(#resBtns == 2)
        -- Click Р on first member (Noxter, T): must increment T by exactly 1 (to 2), not 2
        resBtns[1].scripts.OnClick(resBtns[1])
        t, h, d = readNeeds(scrollChild)
        assert(t == 2 and h == 2 and d == 3, 'Expected 2/2/3 (no double adjust), got ' .. t .. '/' .. h .. '/' .. d)

        -- Click Р on Noxter: must decrement T by exactly 1 (to 1), not 2
        local mainBtn = findButtonByText(scrollChild, 'Р')
        assert(mainBtn)
        mainBtn.scripts.OnClick(mainBtn)
        t, h, d = readNeeds(scrollChild)
        assert(t == 1 and h == 2 and d == 3, 'Expected 1/2/3 (no double adjust), got ' .. t .. '/' .. h .. '/' .. d)
    ''')


def test_statics_rl_roster_polish():
    lua = LuaRuntime(unpack_returned_tuples=True)
    lua.execute(r'''
        UIParent = {}
        UISpecialFrames = {}
        SlashCmdList = {}
        StaticPopupDialogs = {}
        RAID_CLASS_COLORS = {
            WARRIOR = { r = 0.78, g = 0.61, b = 0.43 },
            MAGE = { r = 0.25, g = 0.78, b = 0.92 },
            PRIEST = { r = 1.00, g = 1.00, b = 1.00 },
        }
        C_Timer = { NewTicker = function() return { Cancel = function() end } end }
        function UnitName() return 'Noxter', nil end
        function UnitClass() return 'Warrior', 'WARRIOR' end
        function UnitLevel() return 60 end
        function GetTime() return 1000 end
        function GetServerTime() return 1700000000 end
        function GetRealmName() return 'Forever' end
        function GetGuildInfo() return 'Old Kraken' end
        function IsInGuild() return true end
        function GetNormalizedRealmName() return 'Forever' end
        function GetCVar() return 'Forever' end
        function UIDropDownMenu_SetWidth() end
        function UIDropDownMenu_SetText() end
        function UIDropDownMenu_Initialize() end
        function UIDropDownMenu_CreateInfo() return {} end
        function UIDropDownMenu_AddButton() end
        function strsplit(sep, str)
            local out, pos = {}, 1
            while true do
                local s, e = str:find(sep, pos, true)
                if not s then out[#out + 1] = str:sub(pos); break end
                out[#out + 1] = str:sub(pos, s - 1)
                pos = e + 1
            end
            return unpack(out)
        end

        GameTooltip = {
            shown = false,
            owner = nil,
            anchor = nil,
            text = nil,
            lines = {},
            SetOwner = function(self, owner, anchor)
                self.owner = owner
                self.anchor = anchor
                self.lines = {}
            end,
            SetText = function(self, text)
                self.text = text
            end,
            AddLine = function(self, text)
                table.insert(self.lines, text)
            end,
            Show = function(self)
                self.shown = true
            end,
            Hide = function(self)
                self.shown = false
            end,
        }

        local methods = {}
        function methods:SetAlpha(v) self._alpha = v end
        function methods:SetSize(w, h)
            assert(type(w) == 'number' and type(h) == 'number', 'SetSize requires numbers')
            self.width, self.height = w, h
        end
        function methods:SetWidth(w) self.width = w end
        function methods:SetHeight(h) self.height = h end
        function methods:SetPoint(...) self.points[#self.points + 1] = {...} end
        function methods:SetAllPoints(target) self.allPointsTarget = target end
        function methods:ClearAllPoints() self.points = {} end
        function methods:SetText(v) self.text = v end
        function methods:GetText() return self.text or '' end
        function methods:SetTextColor(...) self.textColor = {...} end
        function methods:SetColorTexture(...) self.color = {...} end
        function methods:SetTexture(...) self.textureArgs = {...} end
        function methods:SetEnabled(v) self.enabled = v end
        function methods:SetShown(v) self.shown = v and true or false end
        function methods:Show() self.shown = true end
        function methods:Hide() self.shown = false end
        function methods:IsShown() return self.shown == true end
        function methods:SetParent(p)
            if self.parent and self.parent.children then
                for i = #self.parent.children, 1, -1 do
                    if self.parent.children[i] == self then
                        table.remove(self.parent.children, i)
                        break
                    end
                end
            end
            self.parent = p
        end
        function methods:GetChildren() return unpack(self.children) end
        function methods:GetRegions() return unpack(self.regions) end
        function methods:SetScript(n, fn) self.scripts[n] = fn end
        function methods:RegisterEvent() end
        function methods:SetScrollChild(c) self.scrollChild = c end
        function methods:GetFontString() return self.fontString end
        function methods:CreateFontString()
            local fs = CreateFrame('FontString', nil, self)
            self.fontStrings[#self.fontStrings + 1] = fs
            return fs
        end
        function methods:CreateTexture(_, layer)
            local t = CreateFrame('Texture', nil, self)
            t._layer = layer
            self.regions[#self.regions + 1] = t
            return t
        end
        local meta = {__index = function(_, key)
            return methods[key] or function() end
        end}
        function CreateFrame(kind, name, parent, template)
            local f = setmetatable({
                _kind = kind, _template = template, parent = parent,
                points = {}, children = {}, regions = {}, fontStrings = {}, scripts = {}, shown = false,
            }, meta)
            if kind == 'Button' and template == 'UIPanelButtonTemplate' then
                f.fontString = CreateFrame('FontString', nil, f)
            end
            if parent and parent.children then
                parent.children[#parent.children + 1] = f
            end
            if name then _G[name] = f end
            return f
        end

        local listeners, pages = {}, {}
        local savedStatic = {
            id = 's1', name = 'Alpha Raid', rl = 'Noxter', size = 20, style = 'progress',
            days = {'Ср', 'Чт'}, timeStart = '20:00', timeEnd = '23:00', loot = 'MS > OS',
            open = true, needs = { T = 0, H = 1, D = 4 }, desc = 'Test desc',
            roster = {
                { name = 'Noxter', classFile = 'WARRIOR', role = 'T' },
                { name = 'Healer1', classFile = 'PRIEST', role = 'H' },
                { name = 'Dps1', classFile = 'MAGE', role = 'D' },
            },
        }
        OldKraken = {
            name = 'OldKraken',
            version = '0.5.16-alpha.1',
            DB = { settings = { staticsPreferredRole = 'T' } },
            On = function(_, ev, fn)
                listeners[ev] = listeners[ev] or {}
                listeners[ev][#listeners[ev] + 1] = fn
            end,
            Fire = function(_, ev, ...)
                for _, fn in ipairs(listeners[ev] or {}) do fn(...) end
            end,
            UIHub = {
                RegisterPage = function(_, key, _, _, fn) pages[key] = fn end,
            },
            GroupFinder = {
                PreferredRole = function() return 'tank' end,
            },
            UIStyle = {
                Colors = {
                    window = {0.025, 0.035, 0.055, 1},
                    header = {0.075, 0.085, 0.11, 1},
                    panel = {0.055, 0.07, 0.095, 0.96},
                    panelEdge = {0.33, 0.26, 0.14, 0.68},
                    button = {0.08, 0.095, 0.125, 1},
                    buttonEdge = {0.20, 0.23, 0.29, 0.85},
                    primaryButton = {0.20, 0.31, 0.56, 1},
                    primaryButtonEdge = {0.33, 0.47, 0.76, 1},
                    dangerButton = {0.38, 0.12, 0.13, 1},
                    dangerButtonEdge = {0.82, 0.32, 0.30, 1},
                    brandGold = {0.88, 0.69, 0.32, 1},
                    selEdge = {0.478, 0.541, 0.980, 1},
                    text = {0.93, 0.94, 0.96},
                    mutedText = {0.63, 0.67, 0.73},
                },
                Font = function() end,
                Input = function() end,
                Dropdown = function() end,
                Window = function() end,
                ScrollBar = function() end,
                Panel = function(frame) frame._panelStyled = true end,
                PanelFrame = function(parent) return CreateFrame('Frame', nil, parent) end,
                Button = function(btn, variant, options)
                    btn._variant = variant
                    btn._options = options
                end,
                MakeRoleIcon = function(parent, _, w, h)
                    local tex = parent:CreateTexture()
                    tex:SetSize(w, h)
                    return tex
                end,
            },
            GuildStatics = {
                GetPlayerIdentity = function() return 'Noxter' end,
                GetPreferredRole = function() return 'T' end,
                IsPlayerOnline = function(_, name) return name ~= 'Dps1' end,
                ListStatics = function() return { savedStatic } end,
                GetStatic = function(_, id) return id == 's1' and savedStatic or nil end,
                GetMyApplications = function() return {} end,
                GetPendingInboxCount = function() return 1 end,
                GetInboxForStatic = function()
                    return {{ id = 'a1', applicant = 'Гість', classFile = 'WARRIOR', role = 'D', attendance = 'full', note = 'hi', status = 'pending' }}
                end,
                GetAnnounceCooldownRemaining = function() return 0 end,
                IsInRoster = function(_, _, name) return name == 'Noxter' or name == 'Healer1' or name == 'Dps1' end,
                GetMyAppFor = function() return nil end,
                TrimUtf8 = function(_, s) return s end,
                BuildArmoryUrl = function(_, n) return 'https://example.com/' .. tostring(n) end,
                RequestSync = function() end,
                SetRosterMemberReserve = function(_, id, memberName, inReserve)
                    if id ~= 's1' then return false end
                    for _, m in ipairs(savedStatic.roster) do
                        if m.name == memberName then
                            local want = (inReserve == true)
                            local was = (m.reserve == true)
                            if was == want then return true end
                            m.reserve = want and true or nil
                            if want then
                                savedStatic.needs[m.role] = savedStatic.needs[m.role] + 1
                            else
                                savedStatic.needs[m.role] = math.max(0, savedStatic.needs[m.role] - 1)
                            end
                            OldKraken:Fire('GUILD_STATICS_CHANGED')
                            return true
                        end
                    end
                    return false
                end,
            },
        }
        _G.GetPages = function() return pages end
    ''')
    lua.execute((ROOT / 'GuildStaticsUI.lua').read_text(encoding='utf-8'))
    lua.execute(r'''
        local function walk(f, fn)
            if fn(f) then return f end
            for _, ch in ipairs(f.children or {}) do
                local res = walk(ch, fn)
                if res then return res end
            end
        end
        local function findAll(f, pred, out)
            out = out or {}
            if pred(f) then out[#out + 1] = f end
            for _, ch in ipairs(f.children or {}) do
                findAll(ch, pred, out)
            end
            return out
        end
        local function findButtonByText(f, text)
            return walk(f, function(n) return n._kind == 'Button' and n.text == text end)
        end
        local function colorEq(c1, c2)
            return c1 and c2
                and math.abs(c1[1] - c2[1]) < 1e-6
                and math.abs(c1[2] - c2[2]) < 1e-6
                and math.abs(c1[3] - c2[3]) < 1e-6
        end

        local pageFrame = GetPages()['statics'](CreateFrame('Frame'))
        local scrollChild = OldKrakenStaticsScroll.scrollChild
        local editBtn = walk(scrollChild, function(n)
            return n._kind == 'Button' and type(n.text) == 'string' and n.text:find('Керувати', 1, true) ~= nil
        end)
        assert(editBtn, 'Expected Керувати button on browse card')
        editBtn.scripts.OnClick(editBtn)

        local muted = OldKraken.UIStyle.Colors.mutedText
        local gold = OldKraken.UIStyle.Colors.brandGold

        -- 6. descPanel is created via makeRecessedBox (BACKGROUND texture, no UIStyle.Panel border)
        local descBox = walk(scrollChild, function(n) return n._kind == 'EditBox' and n.text == 'Test desc' end)
        assert(descBox and descBox.parent, 'Expected descBox inside descPanel')
        local descPanel = descBox.parent
        assert(rawget(descPanel, '_panelStyled') == nil, 'descPanel must use makeRecessedBox, not UIStyle.Panel')
        assert(descPanel.height == 72, 'Expected descPanel height 72')
        local descBg = descPanel.regions[1]
        assert(descBg and descBg._layer == 'BACKGROUND' and descBg.allPointsTarget == descPanel,
            'descPanel must have BACKGROUND texture filling it')
        assert(descBg.color and descBg.color[1] == 0.025 and descBg.color[2] == 0.032
            and descBg.color[3] == 0.048 and descBg.color[4] == 0.85,
            'descPanel must use makeRecessedBox color/alpha')

        -- 4. Reject button has neutral normal state and red hover
        local rejBtn = findButtonByText(scrollChild, 'Відхилити')
        assert(rejBtn, 'Expected Відхилити button in inbox')
        assert(rawget(rejBtn, '_variant') == nil and rejBtn._options and rejBtn._options.rounded == true,
            'Відхилити must use neutral rounded button variant')
        local rejFs = rejBtn:GetFontString()
        assert(colorEq(rejFs.textColor, muted), 'Відхилити normal textColor must be mutedText')
        rejBtn.scripts.OnEnter(rejBtn)
        assert(colorEq(rejFs.textColor, {1, 0.48, 0.43}), 'Відхилити hover textColor must be red')
        rejBtn.scripts.OnLeave(rejBtn)
        assert(colorEq(rejFs.textColor, muted), 'Відхилити OnLeave textColor must restore mutedText')

        -- 7. mCard rows have frameless zebra styling (3 rows: odd 0.90, even 0.55, odd 0.90)
        local xBtns = findAll(scrollChild, function(n) return n._kind == 'Button' and n.text == '×' end)
        assert(#xBtns == 3, 'Expected 3 roster rows with × buttons, got ' .. #xBtns)
        local expectedAlphas = { 0.90, 0.55, 0.90 }
        for i, xBtn in ipairs(xBtns) do
            local mCard = xBtn.parent
            assert(mCard and rawget(mCard, '_panelStyled') == nil, 'mCard must be frameless (no UIStyle.Panel)')
            local rowBg = mCard.regions[1]
            assert(rowBg and rowBg._layer == 'BACKGROUND' and rowBg.allPointsTarget == mCard,
                'mCard must have BACKGROUND zebra texture')
            assert(rowBg.color and rowBg.color[1] == 0.025 and rowBg.color[2] == 0.032
                and rowBg.color[3] == 0.048 and math.abs(rowBg.color[4] - expectedAlphas[i]) < 1e-6,
                'Unexpected zebra alpha on row ' .. i)
        end

        -- 1. Four action buttons in a non-self roster row have size 22x22
        local healerCard = xBtns[2].parent
        local wBtn = findButtonByText(healerCard, 'Ш')
        local resBtn = findButtonByText(healerCard, 'Р')
        local armBtn = findButtonByText(healerCard, 'A')
        local xBtn = findButtonByText(healerCard, '×')
        assert(wBtn and resBtn and armBtn and xBtn, 'Expected all 4 action buttons (Ш, Р, A, ×) on Healer1 row')
        for _, btn in ipairs({ wBtn, resBtn, armBtn, xBtn }) do
            assert(btn.width == 22 and btn.height == 22,
                'Action button ' .. tostring(btn.text) .. ' must be 22x22, got ' .. tostring(btn.width) .. 'x' .. tostring(btn.height))
        end

        -- 2. Tooltip texts and hover handlers for Ш, Р, A, ×
        wBtn.scripts.OnEnter(wBtn)
        assert(GameTooltip.shown and GameTooltip.owner == wBtn and GameTooltip.anchor == 'ANCHOR_TOP'
            and GameTooltip.text == 'Шепнути', 'Expected online whisper tooltip')
        wBtn.scripts.OnLeave(wBtn)
        assert(not GameTooltip.shown, 'Tooltip must hide on OnLeave for Ш')

        local dpsOfflineWBtn = findButtonByText(xBtns[3].parent, 'Ш')
        assert(dpsOfflineWBtn, 'Expected Ш button on offline Dps1 row')
        dpsOfflineWBtn.scripts.OnEnter(dpsOfflineWBtn)
        assert(GameTooltip.shown and GameTooltip.text == 'Гравець офлайн', 'Expected offline whisper tooltip')
        dpsOfflineWBtn.scripts.OnLeave(dpsOfflineWBtn)
        assert(not GameTooltip.shown)

        resBtn.scripts.OnEnter(resBtn)
        assert(GameTooltip.shown and GameTooltip.owner == resBtn and GameTooltip.anchor == 'ANCHOR_TOP'
            and GameTooltip.text == 'Перевести в резерв', 'Expected main->reserve tooltip')
        resBtn.scripts.OnLeave(resBtn)
        assert(not GameTooltip.shown, 'Tooltip must hide on OnLeave for Р')

        armBtn.scripts.OnEnter(armBtn)
        assert(GameTooltip.shown and GameTooltip.owner == armBtn and GameTooltip.anchor == 'ANCHOR_TOP'
            and GameTooltip.text == 'Armory', 'Expected Armory tooltip')
        assert(colorEq(armBtn:GetFontString().textColor, gold), 'Expected gold hover on A')
        armBtn.scripts.OnLeave(armBtn)
        assert(not GameTooltip.shown, 'Tooltip must hide on OnLeave for A')
        assert(colorEq(armBtn:GetFontString().textColor, muted), 'Expected mutedText restore on A')

        -- 3. × button has muted normal state, red hover, and tooltip
        assert(rawget(xBtn, '_variant') == nil and xBtn._options and xBtn._options.rounded == true,
            '× must use neutral rounded button variant')
        local xFs = xBtn:GetFontString()
        assert(colorEq(xFs.textColor, muted), '× normal textColor must be mutedText')
        xBtn.scripts.OnEnter(xBtn)
        assert(colorEq(xFs.textColor, {1, 0.48, 0.43}), '× hover textColor must be red')
        assert(GameTooltip.shown and GameTooltip.owner == xBtn and GameTooltip.anchor == 'ANCHOR_TOP'
            and GameTooltip.text == 'Виключити зі складу статика', 'Expected kick tooltip for ×')
        xBtn.scripts.OnLeave(xBtn)
        assert(colorEq(xFs.textColor, muted), '× OnLeave textColor must restore mutedText')
        assert(not GameTooltip.shown, 'Tooltip must hide on OnLeave for ×')

        -- 5. Reserve counter: zero reserve has no suffix; >0 wraps only (+N) in brandGold
        local rosterPanel = xBtns[1].parent.parent
        local zeroCnt = walk(rosterPanel, function(n) return n._kind == 'FontString' and n.text == '3 / 20' end)
        assert(zeroCnt, 'Expected "3 / 20" without reserve suffix when reserveCount == 0')

        resBtn.scripts.OnClick(resBtn)
        local xBtnsAfter = findAll(scrollChild, function(n) return n._kind == 'Button' and n.text == '×' end)
        local rosterPanelAfter = xBtnsAfter[1].parent.parent
        local resCnt = walk(rosterPanelAfter, function(n)
            return n._kind == 'FontString' and n.text == '2 / 20 |cffe0af51(+1)|r'
        end)
        assert(resCnt, 'Expected "2 / 20 |cffe0af51(+1)|r" with only (+1) wrapped in brandGold')

        local healerResBtnAfter = findButtonByText(xBtnsAfter[2].parent, 'Р')
        assert(healerResBtnAfter)
        healerResBtnAfter.scripts.OnEnter(healerResBtnAfter)
        assert(GameTooltip.shown and GameTooltip.text == 'Повернути в основу',
            'Expected reserve->main tooltip when member is in reserve')
        healerResBtnAfter.scripts.OnLeave(healerResBtnAfter)

        -- 5b. Full main roster keeps Р clickable/hoverable with clear feedback
        local st = OldKraken.GuildStatics:GetStatic('s1')
        local origSize = st.size
        local origSetReserve = OldKraken.GuildStatics.SetRosterMemberReserve
        local printedErrors = {}
        OldKraken.PrintError = function(_, msg) table.insert(printedErrors, msg) end
        st.size = 2
        OldKraken.GuildStatics.SetRosterMemberReserve = function(_, _, _, inReserve)
            if inReserve == false then return false, 'main_full' end
            return true
        end
        local backBtn = findButtonByText(pageFrame, '← До вітрини')
        assert(backBtn, 'Expected ← До вітрини button')
        backBtn.scripts.OnClick(backBtn)
        local editBtnFull = walk(OldKrakenStaticsScroll.scrollChild, function(n)
            return n._kind == 'Button' and type(n.text) == 'string' and n.text:find('Керувати', 1, true) ~= nil
        end)
        assert(editBtnFull, 'Expected Керувати button')
        editBtnFull.scripts.OnClick(editBtnFull)
        local xBtnsFull = findAll(OldKrakenStaticsScroll.scrollChild, function(n) return n._kind == 'Button' and n.text == '×' end)
        local fullResBtn = findButtonByText(xBtnsFull[2].parent, 'Р')
        assert(fullResBtn and fullResBtn.enabled ~= false, 'Reserve Р button must remain clickable for main_full feedback')
        assert(type(fullResBtn._alpha) == 'number' and math.abs(fullResBtn._alpha - 0.45) < 0.01,
            'Reserve Р button must stay visually dimmed when main is full')
        fullResBtn.scripts.OnEnter(fullResBtn)
        assert(GameTooltip.shown and GameTooltip.text == 'Повернути в основу',
            'Expected base tooltip title when main is full')
        assert(GameTooltip.lines and GameTooltip.lines[1] == 'Основний склад статика вже заповнений — спочатку переведіть когось у резерв або звільніть місце.',
            'Expected main_full explanation line in tooltip')
        fullResBtn.scripts.OnLeave(fullResBtn)
        fullResBtn.scripts.OnClick(fullResBtn)
        assert(#printedErrors == 1 and printedErrors[1] == 'Основний склад статика вже заповнений — спочатку переведіть когось у резерв або звільніть місце.',
            'Expected PrintError main_full feedback on clicking dimmed Р button')
        st.size = origSize
        OldKraken.GuildStatics.SetRosterMemberReserve = origSetReserve
        OldKraken.PrintError = nil
        local backBtn2 = findButtonByText(pageFrame, '← До вітрини')
        backBtn2.scripts.OnClick(backBtn2)
        local editBtnRestore = walk(OldKrakenStaticsScroll.scrollChild, function(n)
            return n._kind == 'Button' and type(n.text) == 'string' and n.text:find('Керувати', 1, true) ~= nil
        end)
        editBtnRestore.scripts.OnClick(editBtnRestore)

        -- Free agent modal noteBox must preserve trailing spaces while typing
        UISpecialFrames = UISpecialFrames or {}
        local faTabBtn = findButtonByText(pageFrame, 'Вільні агенти (0)')
        assert(faTabBtn, 'Expected Вільні агенти tab button')
        faTabBtn.scripts.OnClick(faTabBtn)
        local myFaBtn = findButtonByText(pageFrame, '+ Моя анкета')
        assert(myFaBtn, 'Expected + Моя анкета button')
        myFaBtn.scripts.OnClick(myFaBtn)
        assert(OldKrakenStaticsFaAuthorDialog, 'Expected OldKrakenStaticsFaAuthorDialog')
        local specialCount = 0
        for _, n in ipairs(UISpecialFrames or {}) do
            if n == 'OldKrakenStaticsFaAuthorDialog' then specialCount = specialCount + 1 end
        end
        assert(specialCount == 1, 'OldKrakenStaticsFaAuthorDialog must be registered once in UISpecialFrames')
        local faNoteBox = walk(OldKrakenStaticsFaAuthorDialog, function(n) return n._kind == 'EditBox' end)
        assert(faNoteBox and faNoteBox.scripts and faNoteBox.scripts.OnTextChanged, 'Expected noteBox in FA modal')
        faNoteBox.text = 'Шукаю '
        faNoteBox.scripts.OnTextChanged(faNoteBox)
        assert(faNoteBox:GetText() == 'Шукаю ', 'Trailing space must not be stripped while typing: got ' .. tostring(faNoteBox:GetText()))
        faNoteBox.text = 'Шукаю \nрейд'
        faNoteBox.scripts.OnTextChanged(faNoteBox)
        assert(faNoteBox:GetText() == 'Шукаю  рейд', 'Newlines must still be sanitized to spaces: got ' .. tostring(faNoteBox:GetText()))
        local pubBtn = findButtonByText(OldKrakenStaticsFaAuthorDialog, 'Опублікувати анкету')
        assert(pubBtn and pubBtn.enabled == true, 'Publish button for new profile must be enabled')

        -- Editing existing free-agent profile disables Save Changes until a field actually changes
        OldKraken.GuildStatics.GetMyFreeAgents = function()
            return {{
                name = 'Noxter',
                classFile = 'WARRIOR',
                level = 60,
                roles = { 'D' },
                days = { 'Сб', 'Нд' },
                timeStart = '19:00',
                timeEnd = '23:00',
                style = 'progress',
                note = 'Початково',
            }}
        end
        myFaBtn.scripts.OnClick(myFaBtn)
        local saveBtn = findButtonByText(OldKrakenStaticsFaAuthorDialog, 'Зберегти зміни')
        assert(saveBtn, 'Expected Зберегти зміни button when editing existing profile')
        assert(saveBtn.enabled == false, 'Save Changes must be disabled when no changes were made')
        local editNoteBox = walk(OldKrakenStaticsFaAuthorDialog, function(n) return n._kind == 'EditBox' end)
        editNoteBox.text = 'Оновлено'
        editNoteBox.scripts.OnTextChanged(editNoteBox)
        assert(saveBtn.enabled == true, 'Save Changes must be enabled after note edit')
        editNoteBox.text = 'Початково'
        editNoteBox.scripts.OnTextChanged(editNoteBox)
        assert(saveBtn.enabled == false, 'Save Changes must disable again when reverted to original')
        local tankBtn = findButtonByText(OldKrakenStaticsFaAuthorDialog, 'Танк')
        assert(tankBtn, 'Expected role pill button Танк')
        tankBtn.scripts.OnClick(tankBtn)
        assert(saveBtn.enabled == true, 'Save Changes must enable when role is toggled')
        tankBtn.scripts.OnClick(tankBtn)
        assert(saveBtn.enabled == false, 'Save Changes must disable when role is toggled back')

        local dayBtn = findButtonByText(OldKrakenStaticsFaAuthorDialog, 'Пн')
        assert(dayBtn, 'Expected day pill button Пн')
        dayBtn.scripts.OnClick(dayBtn)
        assert(saveBtn.enabled == true, 'Save Changes must enable when day is toggled')
        dayBtn.scripts.OnClick(dayBtn)
        assert(saveBtn.enabled == false, 'Save Changes must disable when day is toggled back')

        local styleBtn = findButtonByText(OldKrakenStaticsFaAuthorDialog, 'Казуал')
        assert(styleBtn, 'Expected style pill button Казуал')
        styleBtn.scripts.OnClick(styleBtn)
        assert(saveBtn.enabled == true, 'Save Changes must enable when style changes')
        local progBtn = findButtonByText(OldKrakenStaticsFaAuthorDialog, 'Прогрес')
        assert(progBtn, 'Expected style pill button Прогрес')
        progBtn.scripts.OnClick(progBtn)
        assert(saveBtn.enabled == false, 'Save Changes must disable when style reverts')

        local chBtn = findButtonByText(OldKrakenStaticsFaAuthorDialog, 'Noxter (60 WARRIOR)')
        assert(chBtn, 'Expected character picker button')
        local prevGetOwnChars = OldKraken.GuildRosterAlts and OldKraken.GuildRosterAlts.GetOwnCharacters
        OldKraken.GuildRosterAlts = OldKraken.GuildRosterAlts or {}
        OldKraken.GuildRosterAlts.GetOwnCharacters = function()
            return {
                { name = 'Noxter', level = 60, classFile = 'WARRIOR', isMain = true },
                { name = 'AltNoxter', level = 60, classFile = 'MAGE', isMain = false },
            }
        end
        myFaBtn.scripts.OnClick(myFaBtn)
        local saveBtn2 = findButtonByText(OldKrakenStaticsFaAuthorDialog, 'Зберегти зміни')
        local chBtn2 = findButtonByText(OldKrakenStaticsFaAuthorDialog, 'Noxter (60 WARRIOR)')
        assert(saveBtn2 and chBtn2 and saveBtn2.enabled == false)
        chBtn2.scripts.OnClick(chBtn2)
        assert(saveBtn2.enabled == true, 'Save Changes must enable when character changes')
        chBtn2.scripts.OnClick(chBtn2)
        assert(saveBtn2.enabled == false, 'Save Changes must disable when character reverts')

        local time20Lbl = walk(OldKrakenStaticsFaAuthorDialog, function(n) return n._kind == 'FontString' and n.text == '20:00' end)
        local time20Btn = time20Lbl and time20Lbl.parent
        local time19Lbl = time20Btn and walk(time20Btn.parent, function(n) return n._kind == 'FontString' and n.text == '19:00' end)
        local time19Btn = time19Lbl and time19Lbl.parent
        assert(time20Btn and time19Btn, 'Expected time menu option buttons')
        time20Btn.scripts.OnClick(time20Btn)
        assert(saveBtn2.enabled == true, 'Save Changes must enable when start time changes')
        time19Btn.scripts.OnClick(time19Btn)
        assert(saveBtn2.enabled == false, 'Save Changes must disable when start time reverts')
        OldKraken.GuildRosterAlts.GetOwnCharacters = prevGetOwnChars
        OldKrakenStaticsFaAuthorDialog:Hide()

        -- Free agent card comment tooltip only appears when noteLbl:IsTruncated() is true
        OldKraken.GuildStatics.GetFreeAgents = function()
            return {
                {
                    name = 'Noxter',
                    classFile = 'WARRIOR',
                    level = 60,
                    roles = { 'D' },
                    days = { 'Сб', 'Нд' },
                    timeStart = '19:00',
                    timeEnd = '23:00',
                    style = 'progress',
                    note = 'Короткий коментар',
                },
                {
                    name = 'OtherPlayer',
                    classFile = 'PRIEST',
                    level = 60,
                    roles = { 'H' },
                    days = { 'Сб', 'Нд' },
                    timeStart = '19:00',
                    timeEnd = '23:00',
                    style = 'progress',
                    note = 'Інший гравець',
                },
            }
        end
        faTabBtn.scripts.OnClick(faTabBtn)
        local faNoteLbl = walk(scrollChild, function(n) return n._kind == 'FontString' and n.text == 'Короткий коментар' end)
        assert(faNoteLbl and faNoteLbl.parent, 'Expected free-agent note label inside noteBox')
        local faCardNoteBox = faNoteLbl.parent
        GameTooltip.shown = false
        GameTooltip.AddLine = GameTooltip.AddLine or function() end
        faNoteLbl.IsTruncated = function() return false end
        faCardNoteBox.scripts.OnEnter(faCardNoteBox)
        assert(not GameTooltip.shown, 'Tooltip must not show when free-agent note is not truncated')
        faNoteLbl.IsTruncated = function() return true end
        faCardNoteBox.scripts.OnEnter(faCardNoteBox)
        assert(GameTooltip.shown and GameTooltip.text == 'Noxter', 'Tooltip must show when free-agent note is truncated')
        faCardNoteBox.scripts.OnLeave(faCardNoteBox)

        -- Free agent modal inherits UIHub scale when opened
        OldKraken.UIHub = OldKraken.UIHub or {}
        OldKraken.UIHub.frame = { GetScale = function() return 1.25 end }
        local origCreateFrame = CreateFrame
        CreateFrame = function(...)
            local f = origCreateFrame(...)
            function f:SetScale(v) self.scale = v end
            return f
        end
        myFaBtn.scripts.OnClick(myFaBtn)
        assert(OldKrakenStaticsFaAuthorDialog.scale == 1.25,
            'Expected OldKrakenStaticsFaAuthorDialog to inherit UIHub scale 1.25')
        OldKrakenStaticsFaAuthorDialog:Hide()

        OldKraken.GuildStatics.GetRosterCounts = OldKraken.GuildStatics.GetRosterCounts or function() return 2, 0, 20 end
        OldKraken.GuildStatics.GetSentFreeAgentInvite = OldKraken.GuildStatics.GetSentFreeAgentInvite or function() return nil end
        local invBtn = findButtonByText(scrollChild, 'Запросити в статик')
        assert(invBtn, 'Expected Запросити в статик button on free-agent card')
        invBtn.scripts.OnClick(invBtn)
        assert(OldKrakenStaticsFaInviteDialog, 'Expected OldKrakenStaticsFaInviteDialog')
        assert(OldKrakenStaticsFaInviteDialog.scale == 1.25,
            'Expected OldKrakenStaticsFaInviteDialog to inherit UIHub scale 1.25')
        invBtn.scripts.OnClick(invBtn)
        local invSpecialCount = 0
        for _, n in ipairs(UISpecialFrames or {}) do
            if n == 'OldKrakenStaticsFaInviteDialog' then invSpecialCount = invSpecialCount + 1 end
        end
        assert(invSpecialCount == 1, 'OldKrakenStaticsFaInviteDialog must be registered once in UISpecialFrames')
        OldKrakenStaticsFaInviteDialog:Hide()

        OldKraken.UIHub.frame = nil
        CreateFrame = origCreateFrame
    ''')


if __name__ == '__main__':
    test_icon_gear_tga()
    test_uihub_settings_gear_icon()
    test_guild_statics_ui_fixes()
    test_guild_statics_ui_followups()
    test_roster_search_clear_button()
    test_statics_reserve_role_needs_ui_r3()
    test_statics_rl_roster_polish()
    print('Live QA UI fixes tests passed')
