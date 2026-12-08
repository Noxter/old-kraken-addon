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
        function methods:SetSize(w, h)
            assert(type(w) == 'number' and type(h) == 'number', 'SetSize requires numbers')
            self.width, self.height = w, h
        end
        function methods:SetWidth(w) self.width = w end
        function methods:SetHeight(h) self.height = h end
        function methods:SetPoint(...) self.points[#self.points + 1] = {...} end
        function methods:ClearAllPoints() self.points = {} end
        function methods:SetText(v) self.text = v end
        function methods:GetText() return self.text or '' end
        function methods:SetEnabled(v) self.enabled = v end
        function methods:SetShown(v) self.shown = v and true or false end
        function methods:Show() self.shown = true end
        function methods:Hide() self.shown = false end
        function methods:IsShown() return self.shown == true end
        function methods:SetParent(p) self.parent = p end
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


if __name__ == '__main__':
    test_icon_gear_tga()
    test_uihub_settings_gear_icon()
    test_guild_statics_ui_fixes()
    test_roster_search_clear_button()
    print('Live QA UI fixes tests passed')
