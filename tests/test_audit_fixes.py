import json
from pathlib import Path

from lupa.lua51 import LuaRuntime


root = Path(__file__).resolve().parents[1]


def run_task1_roster_uihub():
    lua = LuaRuntime(unpack_returned_tuples=True)
    lua.execute(
        '''
        local frames = {}
        local function makeFrame(kind, name, parent)
            local f = {
                _kind = kind, _name = name, _parent = parent,
                _scripts = {}, _shown = true, _text = '',
                _points = {}, _children = {},
            }
            if name then _G[name] = f end
            function f:SetSize() end
            function f:SetWidth() end
            function f:SetHeight() end
            function f:SetPoint(...) self._points[#self._points + 1] = {...} end
            function f:ClearAllPoints() self._points = {} end
            function f:SetAllPoints() end
            function f:SetMovable() end
            function f:EnableMouse() end
            function f:EnableMouseWheel() end
            function f:RegisterForDrag() end
            function f:SetClampedToScreen() end
            function f:SetFrameStrata() end
            function f:SetFrameLevel() end
            function f:SetScale() end
            function f:SetAlpha() end
            function f:GetFrameLevel() return 1 end
            function f:GetFrameStrata() return 'MEDIUM' end
            function f:SetBackdrop() end
            function f:SetBackdropColor() end
            function f:SetBackdropBorderColor() end
            function f:SetAutoFocus() end
            function f:SetTextInsets() end
            function f:SetJustifyH() end
            function f:SetNumeric() end
            function f:SetText(v) self._text = v or '' end
            function f:GetText() return self._text end
            function f:ClearFocus() end
            function f:SetNormalTexture() end
            function f:SetHighlightTexture() end
            function f:SetPushedTexture() end
            function f:SetDisabledTexture() end
            function f:SetNormalFontObject() end
            function f:SetHighlightFontObject() end
            function f:SetHitRectInsets() end
            function f:SetFontObject() end
            function f:RegisterForClicks() end
            function f:RegisterEvent() end
            function f:Enable() end
            function f:Disable() end
            function f:LockHighlight() end
            function f:UnlockHighlight() end
            function f:Show()
                self._shown = true
                if self._scripts.OnShow then self._scripts.OnShow(self) end
            end
            function f:Hide() self._shown = false end
            function f:SetShown(v) if v then self:Show() else self:Hide() end end
            function f:IsShown() return self._shown end
            function f:SetScript(ev, fn) self._scripts[ev] = fn end
            function f:GetScript(ev) return self._scripts[ev] end
            function f:HookScript(ev, fn)
                local prev = self._scripts[ev]
                self._scripts[ev] = function(...) if prev then prev(...) end fn(...) end
            end
            function f:SetScrollChild(child) self._scrollChild = child end
            function f:GetVerticalScroll() return 0 end
            function f:SetVerticalScroll() end
            function f:GetHeight() return 400 end
            function f:GetWidth() return 800 end
            function f:GetFontString()
                if not self._fs then self._fs = self:CreateFontString() end
                return self._fs
            end
            function f:CreateTexture()
                local t = {}
                function t:SetAllPoints() end
                function t:SetPoint() end
                function t:ClearAllPoints() end
                function t:SetSize() end
                function t:SetWidth() end
                function t:SetHeight() end
                function t:SetColorTexture() end
                function t:SetTexture() end
                function t:SetTexCoord() end
                function t:SetVertexColor() end
                function t:SetDesaturated() end
                function t:SetAlpha() end
                function t:Hide() end
                function t:Show() end
                function t:SetShown() end
                return t
            end
            function f:CreateFontString()
                local fs = { _text = '', _shown = true }
                function fs:SetPoint() end
                function fs:ClearAllPoints() end
                function fs:SetWidth() end
                function fs:SetHeight() end
                function fs:SetSize() end
                function fs:GetStringHeight() return 14 end
                function fs:SetJustifyH() end
                function fs:SetWordWrap() end
                function fs:SetJustifyV() end
                function fs:SetText(v) self._text = v or '' end
                function fs:GetText() return self._text end
                function fs:SetTextColor() end
                function fs:SetFontObject() end
                function fs:SetFont() end
                function fs:GetFont() return 'Font.ttf', 12, '' end
                function fs:SetShadowColor() end
                function fs:SetShadowOffset() end
                function fs:SetSpacing() end
                function fs:Show() self._shown = true end
                function fs:Hide() self._shown = false end
                function fs:SetShown(v) self._shown = v and true or false end
                function fs:IsShown() return self._shown end
                return fs
            end
            frames[#frames + 1] = f
            return f
        end

        createdFrames = {}
        UIParent = makeFrame('Frame', 'UIParent')
        UISpecialFrames = {}
        SlashCmdList = {}
        StaticPopupDialogs = {}
        CreateFrame = function(kind, name, parent)
            local f = makeFrame(kind, name, parent)
            createdFrames[#createdFrames + 1] = f
            return f
        end
        UIDropDownMenu_SetWidth = function() end
        UIDropDownMenu_JustifyText = function() end
        UIDropDownMenu_Initialize = function() end
        UIDropDownMenu_SetText = function() end
        UIDropDownMenu_CreateInfo = function() return {} end
        UIDropDownMenu_AddButton = function() end
        UnitName = function() return 'Tester', 'Realm' end
        GetRealmName = function() return 'Realm' end
        GetGuildInfo = function() return 'Old Kraken' end
        IsInGuild = function() return true end
        GetNumGuildMembers = function() return 0 end
        GetTime = function() return 100 end
        GetServerTime = function() return 1700000000 end
        date = os.date
        C_Timer = { After = function(_, fn) fn() end, NewTicker = function() return { Cancel = function() end } end }
        C_ChatInfo = { RegisterAddonMessagePrefix = function() end, SendAddonMessage = function() return true end }

        hubPages = {}
        OldKraken = {
            name = 'OldKraken',
            version = '0.5.3-alpha.1',
            _listeners = {},
            UIHub = {
                RegisterPage = function(_, key, _, _, create) hubPages[key] = create end,
            },
            On = function(self, ev, fn)
                self._listeners[ev] = self._listeners[ev] or {}
                self._listeners[ev][#self._listeners[ev] + 1] = fn
            end,
            Fire = function(self, ev, ...)
                for _, fn in ipairs(self._listeners[ev] or {}) do fn(...) end
            end,
            DB = {
                settings = {
                    roster = { status = 'online', sort = 'name', ascending = true, class = '', search = 'Thrall' }
                },
                roster = { presence = {} },
            },
            Communication = { QueryPresence = function() end },
            UIStyle = {
                Colors = {
                    brandGold = {0.88, 0.69, 0.32, 1},
                    mutedText = {0.63, 0.67, 0.73},
                    text = {0.93, 0.94, 0.96},
                    zebra = {1, 1, 1, 0.035},
                    panelEdge = {0.20, 0.23, 0.29, 0.85},
                },
                Window = function() end,
                Button = function() end,
                Input = function() end,
                Dropdown = function() end,
                Panel = function() end,
                PanelFrame = function(parent) return makeFrame('Frame', nil, parent) end,
                Font = function() end,
                EmblemPath = function() return 'emblem' end,
            },
        }
        '''
    )
    lua.execute((root / 'Database.lua').read_text(encoding='utf-8'))
    lua.execute((root / 'UIHub.lua').read_text(encoding='utf-8'))
    lua.execute((root / 'GuildRoster.lua').read_text(encoding='utf-8'))
    lua.execute(
        '''
        OldKraken.UIHub:RegisterPage('group', 'Групи', '02', function(parent)
            return CreateFrame('Frame', 'DummyGroupPage', parent)
        end)
        OldKraken.UIHub:ShowPage('group')
        OldKraken.UIHub:ShowPage('roster')
        assert(OldKrakenRosterSearchBox ~= nil, 'Roster frame must be created')
        assert(OldKrakenRosterSearchBox:GetText() == 'Thrall', 'Saved search setting must be preserved')
        assert(OldKraken.DB.settings.roster.search == 'Thrall', 'DB setting must remain intact')

        -- Reopening must preserve settings
        OldKraken.UIHub:ShowPage('group')
        OldKraken.UIHub:ShowPage('roster')
        assert(OldKraken.DB.settings.roster.search == 'Thrall', 'Reopening must not overwrite saved settings')

        -- Missing DB.settings, missing roster, and partial roster must initialize in DB without overwriting
        OldKraken.DB.settings = nil
        assert(OldKraken.GuildRoster)
        OldKraken.GuildRoster:Show()
        assert(type(OldKraken.DB.settings) == 'table' and type(OldKraken.DB.settings.roster) == 'table', 'DB.settings.roster must be created')
        assert(OldKraken.DB.settings.roster.status == 'all', 'Default status must be populated')
        assert(OldKraken.DB.settings.roster.class == 'ALL', 'Default class must be ALL')
        assert(OldKraken.DB.settings.roster.sort == 'level', 'Default sort must be level')

        OldKraken.DB.settings = { roster = { search = 'Jaina', class = '', sort = 'name' } }
        OldKraken.GuildRoster:Show()
        assert(OldKraken.DB.settings.roster.search == 'Jaina', 'Partial roster search must be preserved')
        assert(OldKraken.DB.settings.roster.class == 'ALL', 'Empty class must normalize to ALL')
        assert(OldKraken.DB.settings.roster.sort == 'name', 'Valid user sort must be preserved')

        -- Newer schemaVersion > SCHEMA_VERSION skips Database normalization; GuildRoster must still normalize empty class
        OldKrakenDB = {
            schemaVersion = 999,
            settings = { roster = { status = 'all', sort = 'name', ascending = true, class = '', search = '' } },
        }
        OldKraken.Database.Initialize()
        assert(OldKraken.DB.settings.roster.class == '', 'Database.Initialize must not touch schemaVersion > SCHEMA_VERSION')
        OldKraken.GuildRoster:Show()
        assert(OldKraken.DB.settings.roster.class == 'ALL', 'GuildRoster must normalize empty class even when Database skipped normalization')

        -- Verify MatchesFilters via Load/Render with multiple classes
        local mockRoster = {
            { 'Thrall', 'Warchief', 0, 60, 'Warrior', 'Orgrimmar', '', '', true, 0, 'WARRIOR' },
            { 'Jaina', 'Archmage', 1, 60, 'Mage', 'Theramore', '', '', true, 0, 'MAGE' },
        }
        GetNumGuildMembers = function() return #mockRoster end
        GetGuildRosterInfo = function(i) return unpack(mockRoster[i]) end
        OldKraken.DB.settings.roster.class = 'ALL'
        OldKraken.GuildRoster:Load()
        local shownAll = OldKrakenRosterFrame.shownChip.label:GetText()
        assert(tonumber(shownAll:match('%d+')) == 2, 'ALL class filter must show both classes: ' .. shownAll)
        OldKraken.DB.settings.roster.class = 'MAGE'
        OldKraken.GuildRoster:Show()
        assert(OldKraken.DB.settings.roster.class == 'MAGE', 'Valid user class must be preserved')
        OldKraken.GuildRoster:Render()
        local shownMage = OldKrakenRosterFrame.shownChip.label:GetText()
        assert(tonumber(shownMage:match('%d+')) == 1, 'Specific class filter must show only matching class: ' .. shownMage)
        '''
    )


def run_task2_and_task6_group_finder():
    lua = LuaRuntime(unpack_returned_tuples=True)
    lua.execute(
        '''
        local now = 100
        local serverNow = 1700000000
        GetTime = function() return now end
        GetServerTime = function() return serverNow end
        IsInGuild = function() return true end
        GetGuildInfo = function() return 'Old Kraken' end
        GetRealmName = function() return 'Realm' end
        UnitName = function(u)
            if u == 'player' then return 'Alice', 'Sun' end
            return nil
        end
        UnitGetAvailableRoles = function() return true, true, true end
        UnitGroupRolesAssigned = function() return 'NONE' end
        GetNumGroupMembers = function() return 2 end
        IsInRaid = function() return true end
        gfFrames = {}
        CreateFrame = function()
            local f = { _scripts = {} }
            function f:RegisterEvent() end
            function f:SetScript(ev, fn) self._scripts[ev] = fn end
            gfFrames[#gfFrames + 1] = f
            return f
        end
        C_Timer = { After = function() end, NewTicker = function() return { Cancel = function() end } end }

        local sent = {}
        hubPages = {}
        OldKraken = {
            name = 'OldKraken',
            version = '0.5.3-alpha.1',
            _listeners = {},
            UIHub = {
                RegisterPage = function(_, key, _, _, create) hubPages[key] = create end,
            },
            On = function(self, ev, fn)
                self._listeners[ev] = self._listeners[ev] or {}
                self._listeners[ev][#self._listeners[ev] + 1] = fn
            end,
            Fire = function(self, ev, ...)
                for _, fn in ipairs(self._listeners[ev] or {}) do fn(...) end
            end,
            DB = {
                groupFinder = {},
                settings = { groupFinderNotifications = true },
            },
            Communication = {
                handlers = {},
                queue = {},
                RegisterHandler = function(self, kind, fn) self.handlers[kind] = fn end,
                SendProtocol = function(self, kind, payload)
                    sent[#sent + 1] = { kind = kind, payload = payload }
                    return true
                end,
                ClearProtocolState = function() end,
            },
        }
        '''
    )
    lua.execute((root / 'GroupFinder.lua').read_text(encoding='utf-8'))
    lua.execute((root / 'GroupFinderIntegration.lua').read_text(encoding='utf-8'))
    lua.execute(
        '''
        local f = OldKraken.GroupFinder
        f:Initialize('Alice Sun', function(kind, payload) return OldKraken.Communication:SendProtocol(kind, payload) end)

        -- Create and delete 100 own groups
        local deletedPayloads = {}
        for i = 1, 100 do
            local ok, id = f:Create('Group ' .. i, 'other', 'Desc', 5, 1, 60, 'dps', '')
            assert(ok and id, 'Group creation ' .. i .. ' must succeed')
            local key = 'Alice Sun\001' .. id
            deletedPayloads[i] = f:EncodeGroup(f.groups[key])
            assert(f:Delete(id), 'Delete ' .. i .. ' must succeed')
        end

        -- 101st own group must still succeed
        local ok101, id101 = f:Create('Group 101', 'other', 'Desc', 5, 1, 60, 'dps', '')
        assert(ok101 and id101, '101st group creation must not be blocked by tombstones')

        -- Receiving another player's group must still succeed
        local remotePayload = f:EncodeGroup({
            id = '1700000000-999999-1', owner = 'Bob Moon', revision = 1, closed = false,
            title = 'Remote Group', category = 'other', description = 'Hi',
            maxSize = 5, minLevel = 1, maxLevel = 60, role = 'tank',
            members = {'Bob Moon'}, memberRoles = {['Bob Moon'] = 'tank'}, dungeon = '',
        })
        assert(f:ReceiveGroup('Bob Moon', remotePayload), 'Receiving remote group must succeed')

        -- Old ANNOUNCE for a deleted group must not resurrect it
        assert(not f:ReceiveGroup('Alice Sun', deletedPayloads[100]), 'Old ANNOUNCE must not resurrect deleted group')

        -- Prune after GROUP_TTL removes expired tombstones, while deletedGroups fence keeps blocking old ANNOUNCE
        local prevNow = GetTime()
        local t = prevNow + 3601
        GetTime = function() return t end
        local changed = f:Prune()
        assert(changed, 'Prune must report changed when expired tombstones are removed')
        local count = 0
        for _, g in pairs(f.groups) do
            if g.owner == 'Alice Sun' and g.closed and g.hidden then count = count + 1 end
        end
        assert(count == 0, 'Expired owner tombstones must be pruned')
        assert(not f:ReceiveGroup('Alice Sun', deletedPayloads[100]), 'Old ANNOUNCE must still be rejected after Prune')
        assert(not f:ReceiveGroup('Alice Sun', deletedPayloads[1]), 'Old ANNOUNCE beyond MAX_GROUPS must still be rejected')

        -- Stale/repeated CANCEL for deleted group is rejected, while new legitimate group with different ID is accepted
        local staleCancel = f:EncodeGroup({
            id = f._unpackFields(deletedPayloads[100], 215)[1],
            owner = 'Alice Sun', revision = 2, closed = true,
            title = 'Group 100', category = 'other', description = 'Desc',
            maxSize = 5, minLevel = 1, maxLevel = 60, role = 'dps',
            members = {'Alice Sun'}, memberRoles = {['Alice Sun'] = 'dps'}, dungeon = '',
        })
        assert(not f:ReceiveGroup('Alice Sun', staleCancel), 'Repeated/stale CANCEL must be rejected')
        local newRemote = f:EncodeGroup({
            id = '1700000000-888888-1', owner = 'Cara Sun', revision = 1, closed = false,
            title = 'Fresh Group', category = 'other', description = '',
            maxSize = 5, minLevel = 1, maxLevel = 60, role = 'healer',
            members = {'Cara Sun'}, memberRoles = {['Cara Sun'] = 'healer'}, dungeon = '',
        })
        assert(f:ReceiveGroup('Cara Sun', newRemote), 'Legitimate new group with different ID must be accepted')
        '''
    )

    # Test lastBump and roleCapabilities cleanup via integration + Finder
    lua.execute(
        '''
        local f = OldKraken.GroupFinder
        f:Initialize('Alice Sun', function(kind, payload) return OldKraken.Communication:SendProtocol(kind, payload) end)
        local now = 500
        GetTime = function() return now end
        local serverNow = 1700000500
        GetServerTime = function() return serverNow end

        -- Trigger PLAYER_LOGIN on integration frame
        OldKraken.DB = {
            groupFinder = {},
            settings = { groupFinderNotifications = true },
        }
        -- Test roleCapabilities pruning: add stale and active entries
        local ok, id = f:Create('Active Raid', 'other', '', 10, 60, 60, 'tank', '')
        assert(ok)
        local joinPayload = f._pack({'Alice Sun', id, 'healer', 'apply', '1700000500001', '010'})
        assert(f:ReceiveJoin('Carol Star', joinPayload))
        f.roleCapabilities['Stale Player'] = { tank = true, healer = false, dps = false }
        assert(f.roleCapabilities['Carol Star'] ~= nil, 'Active applicant must keep roleCapabilities')
        assert(f.roleCapabilities['Stale Player'] ~= nil)
        f:Prune()
        assert(f.roleCapabilities['Carol Star'] ~= nil, 'Active applicant roleCapabilities must survive Prune')
        assert(f.roleCapabilities['Stale Player'] == nil, 'Stale roleCapabilities must be pruned')

        -- Test GroupFinderIntegration reload + storage.lastBump pruning
        for _, gf in ipairs(gfFrames) do
            if gf._scripts.OnEvent then gf._scripts.OnEvent(gf, 'PLAYER_LOGIN') end
        end
        local okA, idA = f:Create('Group A', 'other', '', 5, 1, 60, 'tank', '')
        local okB, idB = f:Create('Group B', 'other', '', 5, 1, 60, 'dps', '')
        assert(okA and okB)
        f:Changed()
        local store = OldKraken.DB.groupFinder['Realm\001Old Kraken\001Alice']
        assert(store)
        store.lastBump = { [idA] = serverNow, [idB] = serverNow }
        assert(f:Cancel(idA))
        f:Changed()
        assert(store.lastBump[idA] == serverNow, 'Closed (non-hidden) group must keep lastBump for Reopen')
        assert(f:Delete(idB))
        f:Changed()
        assert(store.lastBump[idB] == nil, 'Deleted (hidden) group must prune lastBump')

        -- Simulate reload via PLAYER_LOGIN
        for _, gf in ipairs(gfFrames) do
            if gf._scripts.OnEvent then gf._scripts.OnEvent(gf, 'PLAYER_LOGIN') end
        end
        local restoredB = f.groups['Alice Sun\001' .. idB]
        assert(restoredB and restoredB.closed and restoredB.hidden, 'Deleted tombstone must remain closed and hidden after reload')
        -- Even after Prune + reload, old ANNOUNCE for deleted idB must be rejected
        local staleB = f:EncodeGroup({
            id = idB, owner = 'Alice Sun', revision = 1, closed = false,
            title = 'Group B', category = 'other', description = '',
            maxSize = 5, minLevel = 1, maxLevel = 60, role = 'dps',
            members = {'Alice Sun'}, memberRoles = {['Alice Sun'] = 'dps'}, dungeon = '',
        })
        now = now + 3601
        f:Prune()
        for _, gf in ipairs(gfFrames) do
            if gf._scripts.OnEvent then gf._scripts.OnEvent(gf, 'PLAYER_LOGIN') end
        end
        assert(not f:ReceiveGroup('Alice Sun', staleB), 'Old ANNOUNCE must remain rejected after Prune and reload')

        -- Test per-sender reopen floor survival across SavedVariables reload while closed
        local okC, idC = f:Create('Group C', 'other', '', 5, 1, 60, 'tank', '')
        assert(okC)
        assert(f:ReceiveJoin('App A', f._pack({'Alice Sun', idC, 'healer', 'apply', '100', '010'})))
        assert(f:ReceiveJoin('App B', f._pack({'Alice Sun', idC, 'dps', 'apply', '200', '001'})))
        assert(f:Cancel(idC))
        f:Prune()
        f:Changed()
        for _, gf in ipairs(gfFrames) do
            if gf._scripts.OnEvent then gf._scripts.OnEvent(gf, 'PLAYER_LOGIN') end
        end
        assert(f:Reopen(idC))
        assert(not f:ReceiveJoin('App A', f._pack({'Alice Sun', idC, 'healer', 'apply', '100', '010'})), 'Old JOIN 100 from App A must be rejected after reload+Reopen')
        assert(not f:ReceiveJoin('App B', f._pack({'Alice Sun', idC, 'dps', 'apply', '200', '001'})), 'Old JOIN 200 from App B must be rejected after reload+Reopen')
        assert(f:ReceiveJoin('App A', f._pack({'Alice Sun', idC, 'healer', 'apply', '101', '010'})), 'New JOIN 101 from App A must be accepted despite App B having 200')
        assert(f:ReceiveJoin('App B', f._pack({'Alice Sun', idC, 'dps', 'apply', '201', '001'})), 'New JOIN 201 from App B must be accepted')

        -- Test MAX_DELETED_FENCE (500) eviction boundary
        assert(f:Delete(idC))
        local okFirst, firstId = f:Create('Fence 1', 'other', '', 5, 1, 60, 'dps', '')
        assert(okFirst)
        local firstAnnounce = f:EncodeGroup(f.groups['Alice Sun\001' .. firstId])
        assert(f:Delete(firstId))
        assert(not f:ReceiveGroup('Alice Sun', firstAnnounce), 'Deleted group must be blocked before Prune')
        for i = 1, 500 do
            serverNow = serverNow + 1
            now = now + 1
            local okN, idN = f:Create('Fence Extra ' .. i, 'other', '', 5, 1, 60, 'dps', '')
            assert(okN)
            assert(f:Delete(idN))
        end
        f:Prune()
        local fenceCount = 0
        for _ in pairs(f.deletedGroups) do fenceCount = fenceCount + 1 end
        assert(fenceCount == 500, 'deletedGroups must stay bounded at MAX_DELETED_FENCE (500)')
        -- Evicted oldest ID beyond 500 is documented as outside the bounded fence
        assert(f:ReceiveGroup('Alice Sun', firstAnnounce), 'Evicted oldest ID beyond 500 is no longer in bounded fence')
        '''
    )


def run_task3_4_5_guild_events():
    lua = LuaRuntime(unpack_returned_tuples=True)
    lua.execute(
        '''
        local function makeFrame(kind, name, parent)
            local f = {
                _kind = kind, _name = name, _parent = parent,
                _scripts = {}, _shown = true, _text = '',
                _points = {}, borderEdges = {},
            }
            if name then _G[name] = f end
            function f:SetSize() end
            function f:SetWidth() end
            function f:SetHeight() end
            function f:SetPoint(...) self._points[#self._points + 1] = {...} end
            function f:ClearAllPoints() self._points = {} end
            function f:SetAllPoints() end
            function f:SetMovable() end
            function f:EnableMouse() end
            function f:EnableMouseWheel() end
            function f:RegisterForDrag() end
            function f:SetClampedToScreen() end
            function f:SetFrameStrata() end
            function f:SetFrameLevel() end
            function f:SetScale() end
            function f:SetAlpha() end
            function f:GetFrameLevel() return 1 end
            function f:GetFrameStrata() return 'MEDIUM' end
            function f:SetBackdrop() end
            function f:SetBackdropColor() end
            function f:SetBackdropBorderColor() end
            function f:SetAutoFocus() end
            function f:SetTextInsets() end
            function f:SetJustifyH() end
            function f:SetNumeric() end
            function f:SetMaxLetters() end
            function f:SetMultiLine() end
            function f:SetText(v)
                self._text = v or ''
                if self._scripts.OnTextChanged then self._scripts.OnTextChanged(self) end
            end
            function f:GetText() return self._text end
            function f:ClearFocus() end
            function f:SetNormalTexture() end
            function f:SetHighlightTexture() end
            function f:SetPushedTexture() end
            function f:SetDisabledTexture() end
            function f:SetNormalFontObject() end
            function f:SetHighlightFontObject() end
            function f:SetHitRectInsets() end
            function f:SetFontObject() end
            function f:RegisterForClicks() end
            function f:RegisterEvent() end
            function f:Enable() self._enabled = true end
            function f:Disable() self._enabled = false end
            function f:SetEnabled(v) self._enabled = v and true or false end
            function f:LockHighlight() end
            function f:UnlockHighlight() end
            function f:Show() self._shown = true end
            function f:Hide() self._shown = false end
            function f:SetShown(v) self._shown = v and true or false end
            function f:IsShown() return self._shown end
            function f:SetScript(ev, fn) self._scripts[ev] = fn end
            function f:GetScript(ev) return self._scripts[ev] end
            function f:HookScript(ev, fn)
                local prev = self._scripts[ev]
                self._scripts[ev] = function(...) if prev then prev(...) end fn(...) end
            end
            function f:SetScrollChild() end
            function f:GetHeight() return 400 end
            function f:GetWidth() return 800 end
            function f:SetScale() end
            function f:SetAlpha() end
            function f:EnableMouseWheel() end
            function f:GetFontString()
                if not self._fs then self._fs = self:CreateFontString() end
                return self._fs
            end
            function f:CreateTexture()
                local t = {}
                function t:SetAllPoints() end
                function t:SetPoint() end
                function t:ClearAllPoints() end
                function t:SetSize() end
                function t:SetWidth() end
                function t:SetHeight() end
                function t:SetColorTexture() end
                function t:SetTexture() end
                function t:SetTexCoord() end
                function t:SetVertexColor() end
                function t:SetDesaturated() end
                function t:SetAlpha() end
                function t:Hide() end
                function t:Show() end
                function t:SetShown() end
                return t
            end
            function f:CreateFontString()
                local fs = { _text = '', _shown = true }
                function fs:SetPoint() end
                -- GuildEvents anchors this inline FontString to its toggle button.
                function fs:SetAllPoints() end
                function fs:ClearAllPoints() end
                function fs:SetWidth() end
                function fs:SetHeight() end
                function fs:SetSize() end
                function fs:GetStringHeight() return 14 end
                function fs:SetJustifyH() end
                function fs:SetWordWrap() end
                function fs:SetJustifyV() end
                function fs:SetWordWrap() end
                function fs:SetText(v) self._text = v or '' end
                function fs:GetText() return self._text end
                function fs:SetTextColor() end
                function fs:SetFontObject() end
                function fs:SetFont() end
                function fs:GetFont() return 'Font.ttf', 12, '' end
                function fs:SetShadowColor() end
                function fs:SetShadowOffset() end
                function fs:SetSpacing() end
                function fs:Show() self._shown = true end
                function fs:Hide() self._shown = false end
                function fs:SetShown(v) self._shown = v and true or false end
                function fs:IsShown() return self._shown end
                return fs
            end
            return f
        end

        createdFrames = {}
        UIParent = makeFrame('Frame', 'UIParent')
        UISpecialFrames = {}
        SlashCmdList = {}
        StaticPopupDialogs = {}
        CreateFrame = function(kind, name, parent)
            local f = makeFrame(kind, name, parent)
            createdFrames[#createdFrames + 1] = f
            return f
        end

        dropdownInits = {}
        addedItems = {}
        UIDropDownMenu_SetWidth = function() end
        UIDropDownMenu_JustifyText = function() end
        UIDropDownMenu_Initialize = function(f, fn) dropdownInits[f._name or tostring(f)] = fn end
        UIDropDownMenu_SetText = function(f, text) f._menuText = text end
        UIDropDownMenu_CreateInfo = function() return {} end
        UIDropDownMenu_AddButton = function(item) addedItems[#addedItems + 1] = item end

        invited = {}
        InviteUnit = function(name) invited[#invited + 1] = name end
        GetNumGroupMembers = function() return 2 end
        IsInRaid = function() return true end
        InCombatLockdown = function() return false end
        UnitIsGroupLeader = function() return true end
        UnitIsGroupAssistant = function() return false end
        UnitName = function(u) if u == 'player' then return 'Alice', 'Sun' end end
        GetRealmName = function() return 'Realm' end
        GetGuildInfo = function() return 'Old Kraken' end
        IsInGuild = function() return true end
        GetTime = function() return 100 end
        GetServerTime = function() return 1700000000 end
        date = os.date
        C_Timer = { After = function(_, fn) fn() end, NewTicker = function() return { Cancel = function() end } end }

        hubPages = {}
        OldKraken = {
            name = 'OldKraken',
            version = '0.5.3-alpha.1',
            _listeners = {},
            UIHub = {
                RegisterPage = function(_, key, _, _, create) hubPages[key] = create end,
            },
            On = function(self, ev, fn)
                self._listeners[ev] = self._listeners[ev] or {}
                self._listeners[ev][#self._listeners[ev] + 1] = fn
            end,
            Fire = function(self, ev, ...)
                for _, fn in ipairs(self._listeners[ev] or {}) do fn(...) end
            end,
            DB = { events = {}, settings = { guildEventNotifications = true } },
            Communication = {
                handlers = {},
                queue = {},
                RegisterHandler = function(self, kind, fn) self.handlers[kind] = fn end,
                SendProtocol = function() return true end,
            },
            UIStyle = {
                Colors = {
                    brandGold = {0.88, 0.69, 0.32, 1},
                    mutedText = {0.63, 0.67, 0.73},
                    text = {0.93, 0.94, 0.96},
                    success = {0.41, 0.86, 0.55, 1},
                    neutral = {0.63, 0.67, 0.73, 1},
                    sel = {0.20, 0.28, 0.62, 0.55},
                    selEdge = {0.55, 0.66, 1, 1},
                },
                Window = function() end,
                Button = function() end,
                Dropdown = function() end,
                Input = function() end,
                Panel = function() end,
                Font = function() end,
                PanelFrame = function(parent) return makeFrame('Frame', nil, parent) end,
                StepIndicator = function(parent, number, title)
                    local s = makeFrame('Frame', nil, parent)
                    s.number = s:CreateFontString(); s.title = s:CreateFontString()
                    function s:SetTitle(v) self.title:SetText(v or '') end
                    return s
                end,
                Chip = function(parent, text, options)
                    local c = makeFrame('Button', nil, parent)
                    c.label = c:CreateFontString(); c.label:SetText(text or '')
                    c.active = options and options.active and true or false
                    function c:SetLabel(v) self.label:SetText(v or '') end
                    function c:SetActive(a) self.active = a and true or false end
                    return c
                end,
            },
        }
        '''
    )
    lua.execute((root / 'ActivityCatalog.lua').read_text(encoding='utf-8'))
    lua.execute((root / 'GroupFinder.lua').read_text(encoding='utf-8'))
    lua.execute((root / 'GuildEvents.lua').read_text(encoding='utf-8'))
    lua.execute(
        '''
        local events = OldKraken.GuildEvents
        -- Activate module via PLAYER_LOGIN
        for _, f in ipairs(createdFrames) do
            if f._scripts.OnEvent then f._scripts.OnEvent(f, 'PLAYER_LOGIN') end
        end

        local future = GetServerTime() + 3600
        assert(events:Create('Event One', '', future, 'raid', 40, 'onyxia'))
        assert(events:Create('Event Two', '', future + 600, 'raid', 40, 'hyjalsummit'))
        local store = OldKraken.DB.events.guildCalendarV1['Realm\001Old Kraken\001Alice Sun']
        assert(store and store.owned)
        local k1, k2, id1, id2
        for key, e in pairs(store.owned) do
            if e.title == 'Event One' then k1, id1 = key, e.id
            elseif e.title == 'Event Two' then k2, id2 = key, e.id end
        end
        assert(k1 and k2)
        OldKraken.Communication.handlers.CEVRSVP('Bob Moon', '', OldKraken.GroupFinder._pack({'Alice Sun', id1, 'healer', '1'}))
        assert(events:Decide(k1, 'Bob Moon', 'accepted'))
        OldKraken.Communication.handlers.CEVRSVP('Carol Star', '', OldKraken.GroupFinder._pack({'Alice Sun', id2, 'dps', '1'}))
        assert(events:Decide(k2, 'Carol Star', 'accepted'))

        -- TASK-3a: InviteAll before window is created must not crash
        invited = {}
        assert(events:InviteAll(k1))
        assert(#invited == 1 and invited[1] == 'Bob Moon', 'Accepted participant of Event One must be invited before window exists')
        events:PumpRaidInvites()

        -- TASK-4: _G.allowed must not affect selectMinutes
        _G.allowed = function() return false end
        local page = hubPages.events(UIParent)
        assert(page, 'Events page must be created')

        local minInit = dropdownInits['OldKrakenEventsMinute']
        assert(minInit, 'Minute dropdown initializer must be registered')
        addedItems = {}
        minInit(OldKrakenEventsMinute, 2, 0)
        assert(#addedItems == 15, 'Minute submenu 00-14 must have 15 items')
        for _, item in ipairs(addedItems) do
            assert(not item.disabled, 'Minute item must not be disabled by global _G.allowed')
        end
        addedItems[6].func()
        assert(OldKrakenEventsMinute._menuText == '05', 'Minute selection must update dropdown text')

        -- TASK-3b: InviteAll with another key must not reuse roleFilter from selected event
        page.filterEvent = k1
        page.roleFilter = 'tank'
        invited = {}
        assert(events:InviteAll(k2))
        assert(page.filterEvent == k2, 'filterEvent must switch to passed key')
        assert(page.roleFilter == false, 'roleFilter must reset when InviteAll is called for different event')
        assert(#invited == 1 and invited[1] == 'Carol Star', 'Accepted participant of Event Two must be invited')

        -- TASK-5: Typing in f.title (OnTextChanged) must preserve manualTitle across activity/kind switches
        page:SetCreationMode(true)
        local autoTitle = page.title:GetText()
        assert(autoTitle ~= '', 'Auto-title must be populated in creation mode')
        -- Simulate keyboard typing (bypassing SetText hook, triggering OnTextChanged directly)
        page.title._text = 'Custom Guild Raid'
        page.title:GetScript('OnTextChanged')(page.title)
        -- Trigger syncAutoTitle via the 'No specific location' tile (cards[1])
        local noLocCard = page.activityCards and page.activityCards.cards[1]
        noLocCard:GetScript('OnClick')(noLocCard)
        assert(page.title:GetText() == 'Custom Guild Raid', 'Manual title must not be overwritten on activity change')
        -- Clear field via keyboard and trigger OnTextChanged
        page.title._text = ''
        page.title:GetScript('OnTextChanged')(page.title)
        noLocCard:GetScript('OnClick')(noLocCard)
        assert(page.title:GetText() ~= '', 'Clearing manual title must allow auto-title to resume')
        -- Simulate submit reset and re-opening creation mode
        page.title._text = 'Old Custom Event'
        page.title:GetScript('OnTextChanged')(page.title)
        page.title:SetText('')
        page:SetCreationMode(false)
        page:SetCreationMode(true)
        assert(page.title:GetText() ~= 'Old Custom Event' and page.title:GetText() ~= '', 'Re-opening after submit must reset manualTitle and fill auto-title')

        -- Cancel creation draft must clear manualTitle/autoFilledTitle/title/description
        page.title._text = 'Draft Before Cancel'
        page.title:GetScript('OnTextChanged')(page.title)
        page.cancelCreate:GetScript('OnClick')(page.cancelCreate)
        assert(page.title:GetText() == '', 'Cancel must clear title field')
        page:SetCreationMode(true)
        assert(page.title:GetText() ~= 'Draft Before Cancel' and page.title:GetText() ~= '', 'Re-opening after Cancel must start with fresh auto-title')
        '''
    )


def _make_gf_runtime(initial_db=None, start_time=100, start_server_time=1700000000):
    lua = LuaRuntime(unpack_returned_tuples=True)
    lua.execute(
        '''
        local now = ''' + str(start_time) + '''
        local serverNow = ''' + str(start_server_time) + '''
        GetTime = function() return now end
        GetServerTime = function() return serverNow end
        SetMockTime = function(t, st) now = t; serverNow = st end
        IsInGuild = function() return true end
        GetGuildInfo = function() return 'Old Kraken' end
        GetRealmName = function() return 'Realm' end
        UnitName = function(u)
            if u == 'player' then return 'Alice', 'Sun' end
            return nil
        end
        UnitGetAvailableRoles = function() return true, true, true end
        UnitGroupRolesAssigned = function() return 'NONE' end
        GetNumGroupMembers = function() return 0 end
        IsInRaid = function() return false end
        gfFrames = {}
        CreateFrame = function()
            local f = { _scripts = {} }
            function f:RegisterEvent() end
            function f:SetScript(ev, fn) self._scripts[ev] = fn end
            gfFrames[#gfFrames + 1] = f
            return f
        end
        C_Timer = { After = function() end, NewTicker = function() return { Cancel = function() end } end }
        OldKraken = {
            name = 'OldKraken',
            version = '0.5.3-alpha.1',
            _listeners = {},
            On = function(self, ev, fn)
                self._listeners[ev] = self._listeners[ev] or {}
                self._listeners[ev][#self._listeners[ev] + 1] = fn
            end,
            Fire = function(self, ev, ...)
                for _, fn in ipairs(self._listeners[ev] or {}) do fn(...) end
            end,
            DB = {
                groupFinder = {},
                settings = { groupFinderNotifications = true },
            },
            Communication = {
                handlers = {},
                queue = {},
                RegisterHandler = function(self, kind, fn) self.handlers[kind] = fn end,
                SendProtocol = function() return true end,
                ClearProtocolState = function() end,
            },
        }
        '''
    )
    if initial_db is not None:
        def py_to_lua(val):
            if isinstance(val, dict):
                t = lua.table()
                for k, v in val.items():
                    t[k] = py_to_lua(v)
                return t
            if isinstance(val, list):
                t = lua.table()
                for i, v in enumerate(val, 1):
                    t[i] = py_to_lua(v)
                return t
            return val
        lua.globals().OldKraken.DB = py_to_lua(initial_db)

    lua.execute((root / 'GroupFinder.lua').read_text(encoding='utf-8'))
    lua.execute((root / 'GroupFinderIntegration.lua').read_text(encoding='utf-8'))
    lua.execute(
        '''
        for _, gf in ipairs(gfFrames) do
            if gf._scripts.OnEvent then gf._scripts.OnEvent(gf, 'PLAYER_LOGIN') end
        end
        '''
    )
    return lua


def _export_lua_db(lua):
    def lua_to_py(val):
        if type(val).__name__ == '_LuaTable':
            keys = list(val.keys())
            if keys and all(isinstance(k, int) for k in keys) and sorted(keys) == list(range(1, len(keys) + 1)):
                return [lua_to_py(val[i]) for i in range(1, len(keys) + 1)]
            return {k: lua_to_py(v) for k, v in val.items()}
        return val
    return json.loads(json.dumps(lua_to_py(lua.globals().OldKraken.DB)))


def run_real_persistence_roundtrips():
    # Scenario A: 100 active + 30 deleted (130 total own records) across real LuaRuntime reload
    rt1 = _make_gf_runtime()
    rt1.execute(
        '''
        local f = OldKraken.GroupFinder
        activeIds, deletedIds = {}, {}
        local created = {}
        for i = 1, 100 do
            local ok, id = f:Create('Grp ' .. i, 'other', '', 5, 1, 60, 'dps', '')
            assert(ok and id)
            created[i] = id
            activeIds[id] = true
        end
        for i = 1, 30 do
            assert(f:Delete(created[i]))
            activeIds[created[i]] = nil
            deletedIds[created[i]] = true
        end
        for i = 101, 130 do
            local ok, id = f:Create('Grp ' .. i, 'other', '', 5, 1, 60, 'dps', '')
            assert(ok and id)
            activeIds[id] = true
        end
        f:Changed()
        '''
    )
    saved_a = _export_lua_db(rt1)
    active_a = set(rt1.globals().activeIds.keys())
    deleted_a = set(rt1.globals().deletedIds.keys())
    assert len(active_a) == 100 and len(deleted_a) == 30

    rt2 = _make_gf_runtime(initial_db=saved_a)
    f2 = rt2.globals().OldKraken.GroupFinder
    restored_active, restored_deleted = set(), set()
    for _, g in f2.groups.items():
        if g.closed and g.hidden:
            restored_deleted.add(g.id)
        else:
            assert not g.closed and not g.hidden
            restored_active.add(g.id)
    assert restored_active == active_a, f'Expected 100 active, got {len(restored_active)}'
    assert restored_deleted == deleted_a, f'Expected 30 tombstones, got {len(restored_deleted)}'

    # Scenario B: 100 deleted + 100 active (200 total own records) across real LuaRuntime reload
    rt3 = _make_gf_runtime()
    rt3.execute(
        '''
        local f = OldKraken.GroupFinder
        activeIds, deletedIds = {}, {}
        for i = 1, 100 do
            local ok, id = f:Create('Old ' .. i, 'other', '', 5, 1, 60, 'dps', '')
            assert(ok and id)
            assert(f:Delete(id))
            deletedIds[id] = true
        end
        for i = 1, 100 do
            local ok, id = f:Create('New ' .. i, 'other', '', 5, 1, 60, 'dps', '')
            assert(ok and id)
            activeIds[id] = true
        end
        f:Changed()
        '''
    )
    saved_b = _export_lua_db(rt3)
    active_b = set(rt3.globals().activeIds.keys())
    deleted_b = set(rt3.globals().deletedIds.keys())
    assert len(active_b) == 100 and len(deleted_b) == 100

    rt4 = _make_gf_runtime(initial_db=saved_b)
    f4 = rt4.globals().OldKraken.GroupFinder
    restored_active_b, restored_deleted_b = set(), set()
    for _, g in f4.groups.items():
        if g.closed and g.hidden:
            restored_deleted_b.add(g.id)
        else:
            restored_active_b.add(g.id)
    assert restored_active_b == active_b, f'Expected 100 active, got {len(restored_active_b)}'
    assert restored_deleted_b == deleted_b, f'Expected 100 tombstones, got {len(restored_deleted_b)}'

    # Scenario C: Network ANNOUNCE still capped at MAX_GROUPS=100; updates/duplicates don't bloat count
    rt5 = _make_gf_runtime()
    rt5.execute(
        '''
        local f = OldKraken.GroupFinder
        for i = 1, 100 do
            local p = f:EncodeGroup({
                id = '1700000000-100000-' .. i, owner = 'Remote ' .. i, revision = 1, closed = false,
                title = 'Remote ' .. i, category = 'other', description = '',
                maxSize = 5, minLevel = 1, maxLevel = 60, role = 'dps',
                members = {'Remote ' .. i}, memberRoles = {['Remote ' .. i] = 'dps'}, dungeon = '',
            })
            assert(f:ReceiveGroup('Remote ' .. i, p))
        end
        -- 101st network ANNOUNCE must be rejected
        local p101 = f:EncodeGroup({
            id = '1700000000-100000-101', owner = 'Remote 101', revision = 1, closed = false,
            title = 'Remote 101', category = 'other', description = '',
            maxSize = 5, minLevel = 1, maxLevel = 60, role = 'dps',
            members = {'Remote 101'}, memberRoles = {['Remote 101'] = 'dps'}, dungeon = '',
        })
        assert(not f:ReceiveGroup('Remote 101', p101), '101st network ANNOUNCE must be rejected')
        -- Update to existing group rev=2 succeeds without creating extra entry
        local upd1 = f:EncodeGroup({
            id = '1700000000-100000-1', owner = 'Remote 1', revision = 2, closed = false,
            title = 'Remote 1 Updated', category = 'other', description = '',
            maxSize = 5, minLevel = 1, maxLevel = 60, role = 'dps',
            members = {'Remote 1'}, memberRoles = {['Remote 1'] = 'dps'}, dungeon = '',
        })
        assert(f:ReceiveGroup('Remote 1', upd1), 'Update to existing group must succeed at capacity')
        local total = 0
        for _ in pairs(f.groups) do total = total + 1 end
        assert(total == 100, 'Group count must remain exactly 100')
        '''
    )

    # Real multi-runtime round-trip for reopenFloors, deletedGroups, and lastBump
    rt6 = _make_gf_runtime(start_time=500, start_server_time=1700000500)
    rt6.execute(
        '''
        local f = OldKraken.GroupFinder
        local okC, idC = f:Create('Reopen Roundtrip', 'other', '', 5, 1, 60, 'tank', '')
        local okD, idD = f:Create('Deleted Roundtrip', 'other', '', 5, 1, 60, 'dps', '')
        local okE, idE = f:Create('Closed Bump Roundtrip', 'other', '', 5, 1, 60, 'healer', '')
        assert(okC and okD and okE)
        testIds = { idC = idC, idD = idD, idE = idE }
        staleD = f:EncodeGroup(f.groups['Alice Sun\001' .. idD])

        assert(f:ReceiveJoin('App A', f._pack({'Alice Sun', idC, 'healer', 'apply', '100', '010'})))
        assert(f:ReceiveJoin('App B', f._pack({'Alice Sun', idC, 'dps', 'apply', '200', '001'})))
        assert(f:Cancel(idC))
        f:Prune()

        local store = OldKraken.DB.groupFinder['Realm\001Old Kraken\001Alice']
        store.lastBump = { [idD] = 1700000500, [idE] = 1700000500 }
        assert(f:Delete(idD))
        assert(f:Cancel(idE))
        f:Changed()
        '''
    )
    saved_6 = _export_lua_db(rt6)
    ids6 = dict(rt6.globals().testIds.items())
    stale_d = str(rt6.globals().staleD)

    rt7 = _make_gf_runtime(initial_db=saved_6, start_time=5000, start_server_time=1700005000)
    rt7.globals().testIds = rt7.table(**ids6)
    rt7.globals().staleD = stale_d
    rt7.execute(
        '''
        local f = OldKraken.GroupFinder
        local keyD = 'Alice Sun\001' .. testIds.idD
        assert(f.groups[keyD] ~= nil, 'Deleted tombstone must be restored on reload')
        -- Advance past GROUP_TTL so Prune really expires the tombstone; deletedGroups blocks stale ANNOUNCE.
        SetMockTime(5000 + 3601, 1700005000 + 3601)
        f:Prune()
        assert(f.groups[keyD] == nil, 'Expired tombstone must be pruned by TTL')
        assert(not f:ReceiveGroup('Alice Sun', staleD),
            'deletedGroups must block a stale ANNOUNCE after the tombstone is gone')

        -- Reopen idC in new runtime preserves per-sender floors
        assert(f:Reopen(testIds.idC))
        assert(not f:ReceiveJoin('App A', f._pack({'Alice Sun', testIds.idC, 'healer', 'apply', '100', '010'})))
        assert(not f:ReceiveJoin('App B', f._pack({'Alice Sun', testIds.idC, 'dps', 'apply', '200', '001'})))
        assert(f:ReceiveJoin('App A', f._pack({'Alice Sun', testIds.idC, 'healer', 'apply', '101', '010'})))
        assert(f:ReceiveJoin('App B', f._pack({'Alice Sun', testIds.idC, 'dps', 'apply', '201', '001'})))

        -- lastBump survived for Cancel(idE) and stayed pruned for Delete(idD)
        local store = OldKraken.DB.groupFinder['Realm\001Old Kraken\001Alice']
        assert(store.lastBump[testIds.idD] == nil, 'Deleted group lastBump must remain pruned')
        assert(store.lastBump[testIds.idE] == 1700000500, 'Closed (non-hidden) group lastBump must survive reload')
        '''
    )


if __name__ == '__main__':
    run_task1_roster_uihub()
    run_task2_and_task6_group_finder()
    run_real_persistence_roundtrips()
    run_task3_4_5_guild_events()
    print('PASS: all 6 audit regression checks passed')
