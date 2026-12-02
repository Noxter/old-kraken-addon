from pathlib import Path
import re
from lupa import LuaRuntime

ROOT = Path(__file__).resolve().parents[1]


def test_locale_no_comment_duplicate():
    text = (ROOT / 'Locale.lua').read_text(encoding='utf-8')
    matches = re.findall(r'\["Коментар: "\]\s*=', text)
    assert len(matches) == 1, f'Expected single ["Коментар: "] key, found {len(matches)}'
    assert '["Нотатка: "] = "Note: "' in text

    lua = LuaRuntime(unpack_returned_tuples=True)
    lua.execute('''
        OldKraken = { DB = { settings = { language = 'enUS' } } }
    ''')
    lua.execute((ROOT / 'Locale.lua').read_text(encoding='utf-8'))
    lua.execute('''
        OldKraken.InitializeLocale(OldKraken.DB)
        assert(OldKraken.Translate('Нотатка: ') == 'Note: ')
        assert(OldKraken.Translate('\\nКоментар: ') == '\\nNote: ')
        assert(OldKraken.Translate('Коментар: ') == 'Comment: ')
    ''')


def test_workshop_recipes_masters_cache_invalidation():
    lua = LuaRuntime(unpack_returned_tuples=True)
    lua.execute('''
        OldKraken = {
            _listeners = {},
            On = function(self, ev, fn)
                self._listeners[ev] = self._listeners[ev] or {}
                table.insert(self._listeners[ev], fn)
            end,
            Fire = function(self, ev, ...)
                for _, fn in ipairs(self._listeners[ev] or {}) do fn(...) end
            end,
            UIStyle = { Colors = { mutedText = { 0.68, 0.74, 0.82 }, brandGold = { 0.88, 0.69, 0.32 } }, Window = function() end, Button = function() end, Input = function() end, Dropdown = function() end, Panel = function() end, ScrollBar = function() end },
            Communication = { RegisterHandler = function() end, SendProtocol = function() return true end },
            GroupFinder = { _pack = function(t) return table.concat(t, '|') end, _unpackFields = function() return {} end },
            Workshop = {
                GetAllProfessionMasters = function()
                    _G._mastersCollectCalls = (_G._mastersCollectCalls or 0) + 1
                    return _G._masters
                end,
                GetProfessionMasters = function() return _G._masters end,
                IsGuildMember = function() return true end,
                GetMemberProfessions = function() return {} end,
                ProfessionInfo = function() return { name = 'Ковальство', icon = 136241 } end,
            },
            DB = { settings = { language = 'ukUA' }, workshop = { guilds = {}, recipeCatalog = {} } },
        }
        _G._masters = { { name = 'Alice', profession = 164, rank = 300, max = 300 } }
        _G.UIParent = {}
        _G.UISpecialFrames = {}
        _G.tinsert = table.insert
        _G.tremove = table.remove
        _G.unpack = _G.unpack or table.unpack
        _G.C_Timer = { After = function(_, fn) fn() end, NewTicker = function() end }
        _G.GetGuildInfo = function() return 'Guild' end
        _G.UnitName = function() return 'Alice' end
        _G.GetRealmName = function() return 'Test Realm' end
        _G.IsInGuild = function() return true end
        _G.GetServerTime = function() return 1700000000 end
        _G.GetTime = function() return 100 end
        _G.GetNumGuildMembers = function() return 0 end
        _G.UIDropDownMenu_SetText = function() end
        _G.UIDropDownMenu_SetWidth = function() end
        _G.UIDropDownMenu_JustifyText = function() end
        _G.UIDropDownMenu_Initialize = function() end
        _G.FauxScrollFrame_GetOffset = function() return 0 end
        _G.FauxScrollFrame_SetOffset = function() end
        _G.FauxScrollFrame_Update = function() end
        local noop = function() end
        local mt = { __index = function() return noop end }
        local function makeW(name)
            local w = setmetatable({ _scripts = {}, _events = {}, _shown = false }, mt)
            function w:GetWidth() return 600 end
            function w:GetHeight() return 400 end
            function w:GetStringWidth() return 100 end
            function w:GetStringHeight() return 14 end
            function w:SetSize() end
            function w:SetWidth() end
            function w:SetHeight() end
            function w:SetPoint() end
            function w:SetAllPoints() end
            function w:SetFrameLevel() end
            function w:GetFrameLevel() return 1 end
            function w:EnableMouse() end
            function w:EnableMouseWheel() end
            function w:SetAutoFocus() end
            function w:SetTextInsets() end
            function w:SetMaxBytes() end
            function w:SetScript(k, fn) self._scripts[k] = fn end
            function w:HookScript(k, fn) self._scripts[k] = fn end
            function w:RegisterEvent(ev) self._events[ev] = true end
            function w:Show() self._shown = true end
            function w:Hide() self._shown = false end
            function w:IsShown() return self._shown end
            function w:IsVisible() return self._shown end
            function w:SetText(t) self._text = t end
            function w:GetText() return self._text or '' end
            function w:SetTextColor() end
            function w:SetJustifyH() end
            function w:SetWordWrap() end
            function w:CreateFontString() return makeW() end
            function w:CreateTexture() return makeW() end
            if name then _G[name] = w end
            _G._createdFrames = _G._createdFrames or {}
            table.insert(_G._createdFrames, w)
            return w
        end
        function CreateFrame(_, name) return makeW(name) end
    ''')
    lua.execute((ROOT / 'Locale.lua').read_text(encoding='utf-8'))
    lua.execute((ROOT / 'WorkshopRecipes.lua').read_text(encoding='utf-8'))
    lua.execute('''
        local R = OldKraken.WorkshopRecipes
        R:Show()
        local frame = _G['OldKrakenWorkshopRecipesFrame']
        frame.masterTab._scripts.OnClick(frame.masterTab)
        local callsAfterInit = _G._mastersCollectCalls
        assert(callsAfterInit and callsAfterInit >= 1, 'initial masterTab must collect masters')
        -- Switch to recipes tab, fire WORKSHOP_PROFESSIONS_CHANGED in background, then return to masters
        frame.recipeTab._scripts.OnClick(frame.recipeTab)
        table.insert(_G._masters, { name = 'Bob', profession = 164, rank = 300, max = 300 })
        OldKraken:Fire('WORKSHOP_PROFESSIONS_CHANGED')
        assert(_G._mastersCollectCalls == callsAfterInit, 'I1: background event must not trigger masters UI redraw')
        frame.masterTab._scripts.OnClick(frame.masterTab)
        assert(_G._mastersCollectCalls == callsAfterInit + 1, 'I1: returning to masters must rebuild invalidated cache')

        -- GUILD_ROSTER_UPDATE when masters tab is inactive invalidates cache without redraw;
        -- when masters tab is active and shown, triggers rebuild
        local callsBeforeRoster = _G._mastersCollectCalls
        frame.recipeTab._scripts.OnClick(frame.recipeTab)
        local evFrame
        for _, f in ipairs(_G._createdFrames or {}) do
            if f._events and f._events['GUILD_ROSTER_UPDATE'] then evFrame = f; break end
        end
        assert(evFrame ~= nil, 'WorkshopRecipes event frame must register GUILD_ROSTER_UPDATE')
        evFrame._scripts.OnEvent(evFrame, 'GUILD_ROSTER_UPDATE')
        assert(_G._mastersCollectCalls == callsBeforeRoster, 'I1: GUILD_ROSTER_UPDATE on recipes tab must not collect masters')
        frame.masterTab._scripts.OnClick(frame.masterTab)
        assert(_G._mastersCollectCalls == callsBeforeRoster + 1, 'I1: returning after GUILD_ROSTER_UPDATE must rebuild masters cache')

        -- I8: CaptureView / RestoreView preserves exactMasterQuery, exactMasterLabel, exactMasterText
        R:ShowMasters(555, 0)
        local captured = R:CaptureView()
        assert(captured.exactMasterQuery == 'item:555', 'I8: CaptureView must save exactMasterQuery')
        R:RestoreView(captured)
        assert(R:CaptureView().exactMasterQuery == 'item:555', 'I8: RestoreView must restore exactMasterQuery')
    ''')


def test_i6_and_i8_source_guards():
    orders_src = (ROOT / 'WorkshopOrders.lua').read_text(encoding='utf-8')
    recipes_src = (ROOT / 'WorkshopRecipes.lua').read_text(encoding='utf-8')
    assert "T('Завантаження назви…')" in orders_src
    assert 'math.min(4, #form.previewReagentRows)' in orders_src, 'I6: reagent preview must cap at 4 rows when note is present'
    assert 'window.orderForm.UpdateOrderPreview' in orders_src, 'I6: item data change must refresh order preview'
    assert 'if m.name ~= identity then' in orders_src, 'I8: crafters preview must exclude self'
    assert 'if selectRecipe and rawMasters then' in recipes_src, 'I8: selectRecipe must exclude self from rowMasters'


if __name__ == '__main__':
    test_locale_no_comment_duplicate()
    test_workshop_recipes_masters_cache_invalidation()
    test_i6_and_i8_source_guards()
    print('Audit 0.5.12 regression checks passed')
