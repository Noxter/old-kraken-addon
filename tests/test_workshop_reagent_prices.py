"""Tests for optional TSM/Auctionator reagent price display in WorkshopRecipes."""
from test_workshop_orders import client, tick


def _setup_client():
    lua = client("Pricer", embedded=True)
    tick(lua)
    lua.execute("""
        local scope = OldKraken.DB.workshop.guilds['Realm\\001Guild']
        scope.recipes['Master Mon'] = {
            [3813] = {
                profession = 197,
                item = 7054,
                recipe = 3813,
                name = 'Azure Silk Belt',
                product = 'Azure Silk Belt',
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

        Enum = { CraftingReagentType = { Basic = 1, Optional = 2 } }
        C_Item = {
            GetItemInfo = function(itemID)
                if itemID == 4305 then
                    return 'Bolt of Silk Cloth', '|cffffffff|Hitem:4305::::::::60:::::|h[Bolt of Silk Cloth]|h|r'
                elseif itemID == 7067 then
                    return 'Elemental Water', '|cffffffff|Hitem:7067::::::::60:::::|h[Elemental Water]|h|r'
                elseif itemID == 6260 then
                    return 'Blue Dye', '|cffffffff|Hitem:6260::::::::60:::::|h[Blue Dye]|h|r'
                elseif itemID == 2321 then
                    return 'Fine Thread', '|cffffffff|Hitem:2321::::::::60:::::|h[Fine Thread]|h|r'
                end
                return nil
            end,
            GetItemCount = function() return 0 end,
        }
        C_TradeSkillUI = C_TradeSkillUI or {}
        C_TradeSkillUI.GetRecipeSchematic = function(recipeID)
            if recipeID == 3813 then
                return {
                    reagentSlotSchematics = {
                        { reagentType = 1, quantityRequired = 4, reagents = { { itemID = 4305 } } },
                        { reagentType = 1, quantityRequired = 1, reagents = { { itemID = 7067 } } },
                        { reagentType = 2, quantityRequired = 2, reagents = { { itemID = 6260 } } }, -- Optional -> skip
                        { reagentType = 1, quantityRequired = 2, reagents = { { itemID = 2321 }, { itemID = 4291 } } }, -- multi -> skip
                    },
                }
            end
            return nil
        end

        _tooltipLog = {}
        GameTooltip = {
            SetOwner = function(self, owner, anchor)
                _tooltipLog = { owner = owner, anchor = anchor, lines = {} }
            end,
            SetText = function(self, text) table.insert(_tooltipLog.lines, text) end,
            AddLine = function(self, text) table.insert(_tooltipLog.lines, text) end,
            AddDoubleLine = function(self, left, right) table.insert(_tooltipLog.lines, tostring(left) .. ' ' .. tostring(right)) end,
            SetItemByID = function(self, id) _tooltipLog.itemByID = id end,
            SetHyperlink = function(self, link) _tooltipLog.hyperlink = link end,
            Show = function(self) _tooltipLog.shown = true end,
            Hide = function(self) _tooltipLog.shown = false end,
        }
    """)
    return lua


def test_no_addons_hides_prices():
    lua = _setup_client()
    lua.execute("""
        TSM_API = nil
        Auctionator = nil
        local row = _findRecipeRow(3813)
        assert(row, 'expected recipe row 3813')
        row.scripts.OnClick(row, 'LeftButton')
        local f = OldKraken.UIHub.pages.workshop.frame.recipesView
        for i = 1, 4 do
            local r = f.reagentRows[i]
            assert(r:IsShown(), 'reagent row should be shown')
            assert(not r.priceFrame:IsShown(), 'priceFrame must stay hidden without price addons')
            assert((r.price:GetText() or '') == '', 'price text must be empty')
        end
    """)


def test_tsm_priority_and_auctionator_fallback_and_tooltips():
    lua = _setup_client()
    lua.execute("""
        _tsmCalls = {}
        _aucLinkCalls = {}
        _aucIdCalls = {}
        TSM_API = {
            GetCustomPriceValue = function(source, itemStr)
                table.insert(_tsmCalls, { source, itemStr })
                if itemStr == 'i:4305' then
                    return 4200.6 -- rounds to 4201 copper; x4 = 16804 -> 1g 68s
                elseif itemStr == 'i:7067' then
                    return 0 -- invalid -> fallback to Auctionator
                end
                return nil
            end,
        }
        Auctionator = {
            API = {
                v1 = {
                    GetAuctionPriceByItemLink = function(caller, link)
                        table.insert(_aucLinkCalls, { caller, link })
                        if link:find('7067') then
                            return 85 -- 85m
                        end
                        return nil
                    end,
                    GetAuctionPriceByItemID = function(caller, id)
                        table.insert(_aucIdCalls, { caller, id })
                        return 999999
                    end,
                },
            },
        }

        local row = _findRecipeRow(3813)
        row.scripts.OnClick(row, 'LeftButton')
        local f = OldKraken.UIHub.pages.workshop.frame.recipesView

        -- Row 1: TSM DBMarket x4 (4201 * 4 = 16804 -> 1з 68с)
        local r1 = f.reagentRows[1]
        assert(r1.priceFrame:IsShown(), 'row 1 priceFrame should be shown')
        local p1 = r1.price:GetText()
        assert(p1:find('~') and p1:find('1з') and p1:find('68с'), 'unexpected row 1 price: ' .. tostring(p1))
        assert(r1.priceFrame.priceInfo.source == 'tsm', 'expected TSM priority over Auctionator')
        assert(#_aucLinkCalls == 1, 'Auctionator should not be called for item 4305 when TSM succeeded')

        -- Row 2: TSM returned 0 -> Auctionator fallback (85m)
        local r2 = f.reagentRows[2]
        assert(r2.priceFrame:IsShown(), 'row 2 priceFrame should be shown')
        local p2 = r2.price:GetText()
        assert(p2:find('~') and p2:find('85м'), 'unexpected row 2 price: ' .. tostring(p2))
        assert(r2.priceFrame.priceInfo.source == 'auctionator', 'expected Auctionator fallback')

        -- Row 3 (Optional) and Row 4 (multi-reagent) -> skipped
        assert(not f.reagentRows[3].priceFrame:IsShown(), 'Optional reagent should not show price')
        assert(not f.reagentRows[4].priceFrame:IsShown(), 'Multi-reagent slot should not show price')

        -- Tooltip on reagent row stays standard item tooltip
        r1.scripts.OnEnter(r1)
        assert(_tooltipLog.itemByID == 4305 or (_tooltipLog.hyperlink and _tooltipLog.hyperlink:find('4305')),
               'row OnEnter should show standard item tooltip')

        -- Tooltip on priceFrame shows xN, per-1, source, and disclaimer
        assert(f.reagentsDivider and f.reagentsDivider:IsShown(), 'reagentsDivider should be shown')
        r1.priceFrame.scripts.OnEnter(r1.priceFrame)
        assert(_tooltipLog.shown == true, 'price tooltip should show')
        local joined = table.concat(_tooltipLog.lines, '\\n')
        assert(joined:find('За ×4:') and joined:find('1з') and joined:find('68с'), 'tooltip missing total cost: ' .. joined)
        assert(joined:find('За 1 шт.:') and joined:find('42с'), 'tooltip missing per-unit cost: ' .. joined)
        assert(joined:find('TSM %(DBMarket%)'), 'tooltip missing TSM source: ' .. joined)

        r2.priceFrame.scripts.OnEnter(r2.priceFrame)
        local joined2 = table.concat(_tooltipLog.lines, '\\n')
        assert(not joined2:find('За ×1:'), 'amount==1 tooltip should not duplicate Za x1: ' .. joined2)
        assert(joined2:find('За 1 шт.:') and joined2:find('85м'), 'tooltip missing per-unit cost for amount==1: ' .. joined2)
        assert(joined2:find('Auctionator'), 'tooltip missing Auctionator source: ' .. joined2)
    """)


def test_per_render_deduplication_and_invalid_values():
    lua = _setup_client()
    lua.execute("""
        _tsmCount = 0
        TSM_API = {
            GetCustomPriceValue = function(source, itemStr)
                _tsmCount = _tsmCount + 1
                if itemStr == 'i:4305' then
                    return 0/0 -- NaN -> ignored
                elseif itemStr == 'i:7067' then
                    return math.huge -- inf -> ignored
                end
                error('unexpected boom')
            end,
        }
        Auctionator = {
            API = {
                v1 = {
                    GetAuctionPriceByItemLink = function() error('auc boom') end,
                    GetAuctionPriceByItemID = function() return -50 end,
                },
            },
        }
        C_TradeSkillUI.GetRecipeSchematic = function(recipeID)
            if recipeID == 3813 then
                return {
                    reagentSlotSchematics = {
                        { reagentType = 1, quantityRequired = 2, reagents = { { itemID = 4305 } } },
                        { reagentType = 1, quantityRequired = 3, reagents = { { itemID = 4305 } } },
                        { reagentType = 1, quantityRequired = 1, reagents = { { itemID = 7067 } } },
                    },
                }
            end
            return nil
        end

        local row = _findRecipeRow(3813)
        row.scripts.OnClick(row, 'LeftButton')
        assert(_tsmCount == 2, 'expected 1 TSM call per unique itemID in render, got ' .. tostring(_tsmCount))
        local f = OldKraken.UIHub.pages.workshop.frame.recipesView
        for i = 1, 3 do
            assert(not f.reagentRows[i].priceFrame:IsShown(), 'invalid/error prices must stay hidden')
        end
    """)


def test_gold_silver_boundary_formatting():
    lua = _setup_client()
    lua.execute("""
        TSM_API = {
            GetCustomPriceValue = function(_, itemStr)
                if itemStr == 'i:4305' then
                    return 10005 -- 1g 00s 05c -> ~1з
                elseif itemStr == 'i:7067' then
                    return 10500 -- 1g 05s 00c -> ~1з 05с
                end
                return nil
            end,
        }
        Auctionator = nil
        C_TradeSkillUI.GetRecipeSchematic = function(recipeID)
            if recipeID == 3813 then
                return {
                    reagentSlotSchematics = {
                        { reagentType = 1, quantityRequired = 1, reagents = { { itemID = 4305 } } },
                        { reagentType = 1, quantityRequired = 1, reagents = { { itemID = 7067 } } },
                    },
                }
            end
            return nil
        end

        local row = _findRecipeRow(3813)
        row.scripts.OnClick(row, 'LeftButton')
        local f = OldKraken.UIHub.pages.workshop.frame.recipesView
        local p1 = f.reagentRows[1].price:GetText()
        local p2 = f.reagentRows[2].price:GetText()
        assert(p1:find('1з', 1, true) and not p1:find('с', 1, true) and not p1:find('м', 1, true),
               'expected 10005 to format as ~1з without silver/copper, got: ' .. tostring(p1))
        assert(p2:find('1з', 1, true) and p2:find('05с', 1, true) and not p2:find('м', 1, true),
               'expected 10500 to format as ~1з 05с, got: ' .. tostring(p2))
    """)


if __name__ == "__main__":
    test_no_addons_hides_prices()
    test_tsm_priority_and_auctionator_fallback_and_tooltips()
    test_per_render_deduplication_and_invalid_values()
    test_gold_silver_boundary_formatting()
    print("Workshop reagent price tests passed")
