"""Tests for Shift+Click item/recipe/reagent linking in WorkshopRecipes."""
from test_workshop_orders import client, tick


def _setup_recipes_client():
    lua = client("Linker", embedded=True)
    tick(lua)
    lua.execute("""
        local scope = OldKraken.DB.workshop.guilds['Realm\\001Guild']
        scope.recipes['Master Mon'] = {
            [1001] = {
                profession = 164,
                item = 2848,
                recipe = 1001,
                name = 'Copper Chain Pants',
                product = 'Copper Chain Pants',
                seen = now,
            },
            [2002] = {
                profession = 333,
                item = 0,
                recipe = 2002,
                name = 'Enchant Bracer - Minor Health',
                product = 'Enchant Bracer - Minor Health',
                seen = now,
            },
            [3003] = {
                profession = 164,
                item = 99999,
                recipe = 3003,
                name = 'Uncached Item',
                product = 'Uncached Item',
                seen = now,
            },
        }
        OldKraken:Fire('INITIALIZED', OldKraken.DB)
        OldKraken.WorkshopRecipes:Show()
        local f = OldKraken.UIHub.pages.workshop.frame.recipesView
        assert(f and f:IsShown(), 'recipesView did not open')

        _findRecipeRow = function(recipeID)
            for _, child in ipairs(frames) do
                if type(child.entry) == 'table' and type(child.entry.record) == 'table'
                   and child.entry.record.recipe == recipeID and child.shown ~= false then
                    return child
                end
            end
            return nil
        end

        _linkCalls = { modified = {}, chat = {} }
        _shiftDown = false
        _chatLinkMod = false
        _handleModifiedReturn = true
        _chatInsertReturn = true

        IsShiftKeyDown = function() return _shiftDown end
        IsModifiedClick = function(kind) return kind == 'CHATLINK' and _chatLinkMod end
        HandleModifiedItemClick = function(link)
            table.insert(_linkCalls.modified, link)
            return _handleModifiedReturn
        end
        ChatEdit_InsertLink = function(link)
            table.insert(_linkCalls.chat, link)
            return _chatInsertReturn
        end

        C_Item = {
            GetItemInfo = function(itemID)
                if itemID == 2848 then
                    return 'Copper Chain Pants', '|cff1eff00|Hitem:2848::::::::60:::::|h[Copper Chain Pants]|h|r'
                elseif itemID == 2840 then
                    return 'Copper Bar', '|cffffffff|Hitem:2840::::::::60:::::|h[Copper Bar]|h|r'
                end
                return nil
            end,
        }
        C_TradeSkillUI = C_TradeSkillUI or {}
        C_TradeSkillUI.GetRecipeLink = function(recipeID)
            if recipeID == 2002 then
                return '|cffffd000|Henchant:2002|h[Enchant Bracer - Minor Health]|h|r'
            end
            return nil
        end
        C_TradeSkillUI.GetRecipeSchematic = function(recipeID)
            if recipeID == 1001 then
                return {
                    reagentSlotSchematics = {
                        { quantityRequired = 4, reagents = { { itemID = 2840 } } },
                    },
                }
            end
            return nil
        end
        C_Spell = {
            GetSpellLink = function(spellID)
                if spellID == 2002 then
                    return '|cff71d5ff|Hspell:2002|h[Enchant Bracer - Minor Health]|h|r'
                end
                return nil
            end,
        }
    """)
    return lua


def test_rows_shift_click_links_item_and_spell_and_preserves_normal_click():
    lua = _setup_recipes_client()
    lua.execute("""
        local f = OldKraken.UIHub.pages.workshop.frame.recipesView
        local itemRow = _findRecipeRow(1001)
        local spellRow = _findRecipeRow(2002)
        assert(itemRow and spellRow, 'expected recipe rows not found')

        -- Normal click selects the recipe row (regression check).
        _shiftDown = false
        itemRow.scripts.OnClick(itemRow, 'LeftButton')
        assert(f.detailTitle:GetText():find('Copper Chain Pants', 1, true), 'normal click did not select itemRow')
        assert(#_linkCalls.modified == 0 and #_linkCalls.chat == 0)

        -- Shift+LeftButton on itemRow inserts itemLink and does NOT change selection to spellRow.
        _shiftDown = true
        spellRow.scripts.OnClick(spellRow, 'LeftButton')
        assert(#_linkCalls.modified == 1)
        assert(_linkCalls.modified[1] == '|cffffd000|Henchant:2002|h[Enchant Bracer - Minor Health]|h|r')
        assert(f.detailTitle:GetText():find('Copper Chain Pants', 1, true), 'Shift+Click changed selected recipe')

        -- IsModifiedClick('CHATLINK') also triggers linking on itemRow.
        _shiftDown = false
        _chatLinkMod = true
        itemRow.scripts.OnClick(itemRow, 'LeftButton')
        assert(#_linkCalls.modified == 2)
        assert(_linkCalls.modified[2] == '|cff1eff00|Hitem:2848::::::::60:::::|h[Copper Chain Pants]|h|r')

        -- RightButton with Shift must NOT link.
        _shiftDown = true
        _chatLinkMod = false
        itemRow.scripts.OnClick(itemRow, 'RightButton')
        assert(#_linkCalls.modified == 2)

        -- Uncached item (itemID > 0, GetItemInfo returns nil) must not fall back to recipeID and must not select.
        local uncachedRow = _findRecipeRow(3003)
        assert(uncachedRow, 'uncachedRow missing')
        uncachedRow.scripts.OnClick(uncachedRow, 'LeftButton')
        assert(#_linkCalls.modified == 2)
        assert(f.detailTitle:GetText():find('Copper Chain Pants', 1, true), 'uncached Shift+Click changed selection')
    """)


def test_picker_mode_shift_click_does_not_pick_or_close():
    lua = _setup_recipes_client()
    lua.execute("""
        local picked = false
        OldKraken.WorkshopRecipes:Choose(function() picked = true end)
        assert(OldKraken.WorkshopRecipes:IsPicking())

        local itemRow = _findRecipeRow(1001)
        _shiftDown = true
        itemRow.scripts.OnClick(itemRow, 'LeftButton')
        assert(#_linkCalls.modified == 1)
        assert(not picked, 'Shift+Click unexpectedly triggered recipe picker callback')
        assert(OldKraken.WorkshopRecipes:IsPicking(), 'Shift+Click unexpectedly closed picker')

        -- Normal click still picks and closes.
        _shiftDown = false
        itemRow.scripts.OnClick(itemRow, 'LeftButton')
        assert(picked, 'normal click in picker mode did not invoke callback')
        assert(not OldKraken.WorkshopRecipes:IsPicking())
    """)


def test_reagent_rows_and_detail_hover_on_mouse_up_and_masters_tab():
    lua = _setup_recipes_client()
    lua.execute("""
        local f = OldKraken.UIHub.pages.workshop.frame.recipesView
        local itemRow = _findRecipeRow(1001)
        _shiftDown = false
        itemRow.scripts.OnClick(itemRow, 'LeftButton')

        -- Reagent row 1 has itemID = 2840 (Copper Bar).
        local r1 = f.reagentRows[1]
        assert(r1 and r1.itemID == 2840 and r1.shown ~= false, 'reagent row 1 not populated')

        _shiftDown = true
        r1.scripts.OnMouseUp(r1, 'RightButton')
        assert(#_linkCalls.modified == 0, 'RightButton on reagentRow should not link')

        r1.scripts.OnMouseUp(r1, 'LeftButton')
        assert(#_linkCalls.modified == 1)
        assert(_linkCalls.modified[1] == '|cffffffff|Hitem:2840::::::::60:::::|h[Copper Bar]|h|r')

        -- Overflow '...' row has itemID == nil and must safely no-op.
        local r2 = f.reagentRows[2]
        r2.itemID = nil
        r2.scripts.OnMouseUp(r2, 'LeftButton')
        assert(#_linkCalls.modified == 1)

        -- detailHover OnMouseUp links the selected recipe item.
        assert(f.detailHover and f.detailHover.scripts.OnMouseUp)
        f.detailHover.scripts.OnMouseUp(f.detailHover, 'LeftButton')
        assert(#_linkCalls.modified == 2)
        assert(_linkCalls.modified[2] == '|cff1eff00|Hitem:2848::::::::60:::::|h[Copper Chain Pants]|h|r')

        -- On 'masters' tab, detailHover must not link.
        f.masterTab.scripts.OnClick(f.masterTab)
        assert(OldKraken.WorkshopRecipes:GetTab() == 'masters')
        f.detailHover.scripts.OnMouseUp(f.detailHover, 'LeftButton')
        assert(#_linkCalls.modified == 2, 'detailHover linked on masters tab')
    """)


def test_spell_link_and_chat_edit_insert_link_fallbacks():
    lua = _setup_recipes_client()
    lua.execute("""
        local spellRow = _findRecipeRow(2002)
        _shiftDown = true

        -- Fallback 1: C_TradeSkillUI.GetRecipeLink returns nil -> C_Spell.GetSpellLink is used.
        C_TradeSkillUI.GetRecipeLink = function() return nil end
        spellRow.scripts.OnClick(spellRow, 'LeftButton')
        assert(#_linkCalls.modified == 1)
        assert(_linkCalls.modified[1] == '|cff71d5ff|Hspell:2002|h[Enchant Bracer - Minor Health]|h|r')

        -- Fallback 2: HandleModifiedItemClick returns false -> ChatEdit_InsertLink is called.
        _handleModifiedReturn = false
        _chatInsertReturn = nil  -- verify nil return from ChatEdit_InsertLink does not error
        spellRow.scripts.OnClick(spellRow, 'LeftButton')
        assert(#_linkCalls.chat == 1)
        assert(_linkCalls.chat[1] == '|cff71d5ff|Hspell:2002|h[Enchant Bracer - Minor Health]|h|r')

        -- Fallback 3: HandleModifiedItemClick is absent -> ChatEdit_InsertLink is called directly.
        HandleModifiedItemClick = nil
        local itemRow = _findRecipeRow(1001)
        itemRow.scripts.OnClick(itemRow, 'LeftButton')
        assert(#_linkCalls.chat == 2)
        assert(_linkCalls.chat[2] == '|cff1eff00|Hitem:2848::::::::60:::::|h[Copper Chain Pants]|h|r')
    """)


if __name__ == "__main__":
    test_rows_shift_click_links_item_and_spell_and_preserves_normal_click()
    test_picker_mode_shift_click_does_not_pick_or_close()
    test_reagent_rows_and_detail_hover_on_mouse_up_and_masters_tab()
    test_spell_link_and_chat_edit_insert_link_fallbacks()
    print("Workshop recipe link tests passed")
