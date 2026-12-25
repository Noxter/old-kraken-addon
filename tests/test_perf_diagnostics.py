import runpy
from pathlib import Path
from lupa.lua51 import LuaRuntime

ROOT = Path(__file__).resolve().parents[1]
LOCALE = (ROOT / 'Locale.lua').read_text(encoding='utf-8')
CORE = (ROOT / 'Core.lua').read_text(encoding='utf-8')
COMM = (ROOT / 'Communication.lua').read_text(encoding='utf-8')
DB = (ROOT / 'Database.lua').read_text(encoding='utf-8')
GF = (ROOT / 'GroupFinder.lua').read_text(encoding='utf-8')
WORKSHOP = (ROOT / 'Workshop.lua').read_text(encoding='utf-8')
RECIPES = (ROOT / 'WorkshopRecipes.lua').read_text(encoding='utf-8')
SYNC = (ROOT / 'WorkshopSync.lua').read_text(encoding='utf-8')


def test_core_perf_commands_and_metrics():
    for lang in ('ukUA', 'enUS'):
        lua = LuaRuntime(unpack_returned_tuples=True)
        lua.globals()._lang = lang
        lua.execute(
            '''
            printed = {}
            function print(...)
                local parts = {}
                for i = 1, select('#', ...) do parts[#parts + 1] = tostring(select(i, ...)) end
                printed[#printed + 1] = table.concat(parts, ' ')
            end
            function CreateFrame()
                return { RegisterEvent = function() end, SetScript = function() end }
            end
            Enum = {
                AddOnProfilerMetric = {
                    RecentAverageTime = 1,
                    SessionAverageTime = 2,
                    PeakTime = 3,
                    CountTimeOver5Ms = 4,
                    CountTimeOver10Ms = 5,
                    CountTimeOver50Ms = 6,
                }
            }
            C_AddOnProfiler = {
                GetAddOnMetric = function(name, metric)
                    local vals = { [1]=1.25, [2]=2.5, [3]=15.0, [4]=10, [5]=3, [6]=1 }
                    return vals[metric]
                end
            }
            OldKraken = {}
            '''
        )
        lua.execute(LOCALE)
        lua.execute('OldKraken.InitializeLocale({ settings = { language = _lang } })')
        lua.execute(CORE)
        lua.execute(
            '''
            assert(OldKraken.perfEnabled == false)
            assert(OldKraken:HandlePerfCommand('other') == false)
            assert(OldKraken:HandlePerfCommand('PERF') == true)
            assert(OldKraken:HandlePerfCommand('  PERF ON  ') == true)
            assert(OldKraken.perfEnabled == true)
            OldKraken:PerfRecord('comm.pump', 12.5)
            OldKraken:PerfRecord('comm.pump', 2.5)
            OldKraken:PerfRecord('wk.sync', 60.0)
            OldKraken:PerfRecord('roster.filter', 1.5, 500)
            assert(OldKraken:HandlePerfCommand('perf') == true)
            local out = table.concat(printed, '\\n')
            assert(out:find('C_AddOnProfiler: recent=1.25ms, session=2.50ms, peak=15.00ms, >5ms=10, >10ms=3, >50ms=1', 1, true))
            assert(out:find('wk.sync: calls=1, total=60.00ms, avg=60.00ms, max=60.00ms (>5:1 >10:1 >50:1)', 1, true))
            assert(out:find('comm.pump: calls=2, total=15.00ms, avg=7.50ms, max=12.50ms (>5:1 >10:1 >50:0)', 1, true))
            assert(out:find('roster.filter: calls=1, total=1.50ms, avg=1.50ms, max=1.50ms (>5:0 >10:0 >50:0), items=500 (avg=500.0)', 1, true))
            assert(OldKraken:HandlePerfCommand('perf reset') == true)
            assert(next(OldKraken.perfStats) == nil)
            assert(OldKraken:HandlePerfCommand('perf off') == true)
            assert(OldKraken.perfEnabled == false)
            '''
        )


def test_comm_hex_codec_and_cache_counters():
    lua = LuaRuntime(unpack_returned_tuples=True)
    lua.execute(
        '''
        now = 1000
        serverNow = 1700000000
        function GetTime() return now end
        function GetServerTime() return serverNow end
        function AdvanceTime(dt) now = now + dt end
        function IsInGuild() return true end
        function GetGuildInfo() return 'Kraken' end
        function UnitName() return 'Alice' end
        function CreateFrame()
            local f = { scripts = {} }
            function f:RegisterEvent() end
            function f:SetScript(name, fn) self.scripts[name] = fn end
            return f
        end
        sentMessages = {}
        C_ChatInfo = {
            RegisterAddonMessagePrefix = function() return true end,
            SendAddonMessage = function(prefix, msg, chan)
                sentMessages[#sentMessages + 1] = {prefix, msg, chan}
                return 0
            end
        }
        OldKraken = { Print = function() end }
        '''
    )
    lua.execute(COMM)
    lua.execute(
        '''
        local Comm = OldKraken.Communication
        Comm.ready = true
        local received = {}
        assert(Comm:RegisterHandler('QUERY', function(sender, id, payload)
            received[#received + 1] = {sender = sender, id = id, payload = payload}
        end))

        -- Round-trip ASCII, UTF-8, and delimiters via SendProtocol -> Pump -> OnAddonMessage
        local sample = 'Привіт^123|cffa335ee|Hitem:19019|h[Test]|h|r\\001ҐґЄєІіЇї'
        assert(Comm:SendProtocol('QUERY', sample))
        while #Comm.queue > 0 do Comm:Pump() end
        assert(#sentMessages >= 1)
        for _, m in ipairs(sentMessages) do
            Comm:OnAddonMessage(m[1], m[2], m[3], 'Bob')
        end
        assert(#received == 1 and received[1].payload == sample, 'UTF-8/delimiter hex round-trip mismatch')

        -- Assembly cap at 1024 and TTL prune recovery
        for i = 1, 1024 do
            local p = 'GF2^QUERY^1-' .. i .. '-1^1^2^' .. string.rep('41', 80)
            Comm:OnAddonMessage('OLDKRKN', p, 'GUILD', 'Sender' .. i)
        end
        local beforeInvalid = Comm.stats.invalid
        Comm:OnAddonMessage('OLDKRKN', 'GF2^QUERY^1-1025-1^1^2^' .. string.rep('41', 80), 'GUILD', 'Overflow')
        assert(Comm.stats.invalid == beforeInvalid + 1)

        -- Advance past CACHE_TTL (120s) so Prune clears old assemblies and allows new ones
        AdvanceTime(130)
        Comm:OnAddonMessage('OLDKRKN', 'GF2^QUERY^1-1026-1^1^2^' .. string.rep('41', 80), 'GUILD', 'AfterPrune')
        assert(Comm.stats.invalid == beforeInvalid + 1)
        '''
    )


def test_export_snapshot_meta_matches_export_snapshot():
    lua = LuaRuntime(unpack_returned_tuples=True)
    lua.execute(
        '''
        now = 1000
        serverNow = 1700000000
        function GetTime() return now end
        function GetServerTime() return serverNow end
        function IsInGuild() return true end
        function GetGuildInfo() return 'Kraken' end
        function GetRealmName() return 'Forever' end
        function strsplit(sep, s)
            local out = {}
            local start = 1
            while true do
                local idx = s:find(sep, start, true)
                if not idx then
                    out[#out + 1] = s:sub(start)
                    break
                end
                out[#out + 1] = s:sub(start, idx - 1)
                start = idx + #sep
            end
            return unpack(out)
        end
        function UnitName() return 'Alice' end
        eventFrames = {}
        function CreateFrame()
            local f = { scripts = {}, shown = false }
            function f:RegisterEvent() end
            function f:SetScript(name, fn)
                self.scripts[name] = fn
                if name == 'OnEvent' then eventFrames[#eventFrames + 1] = self end
            end
            function f:HookScript() end
            function f:Show() self.shown = true end
            function f:Hide() self.shown = false end
            function f:IsShown() return self.shown end
            function f:SetSize() end
            function f:SetPoint() end
            function f:SetMovable() end
            function f:EnableMouse() end
            function f:RegisterForDrag() end
            function f:CreateFontString() return CreateFrame() end
            function f:CreateTexture() return CreateFrame() end
            function f:SetText() end
            function f:SetJustifyH() end
            function f:SetTextColor() end
            function f:SetFont() end
            function f:SetShadowColor() end
            function f:SetShadowOffset() end
            function f:SetSpacing() end
            function f:SetAlpha() end
            function f:SetColorTexture() end
            function f:SetTexture() end
            function f:SetTexCoord() end
            return f
        end
        C_ChatInfo = { RegisterAddonMessagePrefix = function() return true end }
        UISpecialFrames = {}
        OldKrakenDB = {}
        OldKraken = {
            version = '0.5.7-alpha.1',
            _listeners = {},
            On = function(self, name, fn) self._listeners[name] = self._listeners[name] or {}; table.insert(self._listeners[name], fn) end,
            Fire = function(self, name, ...) for _, fn in ipairs(self._listeners[name] or {}) do fn(...) end end,
            Print = function() end,
            PrintError = function() end,
            UIStyle = { Colors = { brandGold = {1,1,1}, mutedText = {1,1,1} }, Window = function() end, Button = function() end, Input = function() end, Panel = function() end, Dropdown = function() end },
        }
        '''
    )
    lua.execute(DB)
    lua.execute('OldKraken.Database.Initialize()')
    lua.execute(COMM)
    lua.execute(GF)
    lua.execute(WORKSHOP)
    lua.execute(RECIPES)
    lua.execute(
        '''
        OldKraken.DB.workshop = OldKraken.DB.workshop or {}
        OldKraken.DB.workshop.guilds = OldKraken.DB.workshop.guilds or {}
        local scope = OldKraken.DB.workshop.guilds['Forever\\001Kraken']
        if not scope then
            OldKraken.DB.workshop.guilds['Forever\\001Kraken'] = {}
            scope = OldKraken.DB.workshop.guilds['Forever\\001Kraken']
        end
        scope.recipes = scope.recipes or {}
        scope.recipes['Alice'] = {
            [101] = {recipe=101, item=201, profession=164, seen=serverNow, name='R1', product='P1'},
            [102] = {recipe=102, item=0, profession=333, seen=serverNow, name='R2', product=''},
        }
        scope.recipeTombstones = scope.recipeTombstones or {}
        scope.recipeTombstones['Alice'] = {
            [103] = {recipe=103, item=203, profession=164, seen=serverNow, name='R3', product='P3'},
        }
        scope.recipeVersions = scope.recipeVersions or {}
        scope.recipeVersions['Alice'] = 42
        for _, f in ipairs(eventFrames) do
            if type(f.scripts.OnEvent) == 'function' then f.scripts.OnEvent(f, 'PLAYER_LOGIN') end
        end
        local rev1, list = OldKraken.WorkshopRecipes:ExportSnapshot()
        local rev2, total = OldKraken.WorkshopRecipes:ExportSnapshotMeta()
        assert(rev1 == 42 and type(list) == 'table' and #list == 3, 'ExportSnapshot failed')
        assert(rev2 == rev1 and total == #list, 'ExportSnapshotMeta mismatch')
        '''
    )


def test_part1_filters_skip_non_target_multipart():
    lua = LuaRuntime(unpack_returned_tuples=True)
    lua.execute(
        '''
        now = 1000
        serverNow = 1700000000
        function GetTime() return now end
        function GetServerTime() return serverNow end
        function IsInGuild() return true end
        function GetGuildInfo() return 'Kraken' end
        function UnitName() return 'Bob' end
        function CreateFrame()
            local f = { scripts = {} }
            function f:RegisterEvent() end
            function f:SetScript(name, fn) self.scripts[name] = fn end
            return f
        end
        sentMessages = {}
        C_ChatInfo = {
            RegisterAddonMessagePrefix = function() return true end,
            SendAddonMessage = function(prefix, msg, chan)
                sentMessages[#sentMessages + 1] = {prefix, msg, chan}
                return 0
            end
        }
        OldKraken = { Print = function() end }
        '''
    )
    lua.execute(COMM)
    lua.execute(GF)
    lua.execute(
        '''
        local Comm = OldKraken.Communication
        Comm.ready = true
        local wrpageCalls = 0
        assert(Comm:RegisterHandler('WRPAGE', function() wrpageCalls = wrpageCalls + 1 end))
        Comm.part1Filters.WRPAGE = function(part1)
            local first, last, sz = part1:find('(%d+):', 1)
            if first ~= 1 or not sz then return true end
            sz = tonumber(sz)
            return part1:sub(last + 1, last + sz) == 'Bob'
        end

        -- 2-part payload targeted at 'Alice' (not 'Bob')
        local alicePayload = OldKraken.GroupFinder._pack({'Alice', 'Crafter', '7', '1', '1', string.rep('x', 80)})
        assert(#alicePayload > 80)
        assert(Comm:SendProtocol('WRPAGE', alicePayload))
        while #Comm.queue > 0 do Comm:Pump() end
        assert(#sentMessages >= 2)
        for _, m in ipairs(sentMessages) do
            Comm:OnAddonMessage(m[1], m[2], m[3], 'Alice')
        end
        assert(wrpageCalls == 0, 'non-target WRPAGE must be skipped by part1Filters')
        assert(Comm.stats.received == 0, 'non-target WRPAGE must not increment received')

        -- 2-part payload targeted at 'Bob' succeeds
        sentMessages = {}
        local bobPayload = OldKraken.GroupFinder._pack({'Bob', 'Crafter', '7', '1', '1', string.rep('y', 80)})
        assert(Comm:SendProtocol('WRPAGE', bobPayload))
        while #Comm.queue > 0 do Comm:Pump() end
        assert(#sentMessages >= 2)
        for _, m in ipairs(sentMessages) do
            Comm:OnAddonMessage(m[1], m[2], m[3], 'Alice')
        end
        assert(wrpageCalls == 1 and Comm.stats.received == 1, 'target WRPAGE must be delivered')

        -- Out-of-order 3-part non-target WRPAGE (part 2 -> part 1 -> part 3 -> replay part 2) cleans up assembly
        sentMessages = {}
        local oooPayload = OldKraken.GroupFinder._pack({'Alice', 'Crafter', '8', '1', '1', string.rep('z', 180)})
        assert(Comm:SendProtocol('WRPAGE', oooPayload))
        while #Comm.queue > 0 do Comm:Pump() end
        assert(#sentMessages == 3)
        local beforeInvalid = Comm.stats.invalid
        Comm:OnAddonMessage(sentMessages[2][1], sentMessages[2][2], sentMessages[2][3], 'Alice')
        Comm:OnAddonMessage(sentMessages[1][1], sentMessages[1][2], sentMessages[1][3], 'Alice')
        Comm:OnAddonMessage(sentMessages[3][1], sentMessages[3][2], sentMessages[3][3], 'Alice')
        Comm:OnAddonMessage(sentMessages[2][1], sentMessages[2][2], sentMessages[2][3], 'Alice')
        assert(wrpageCalls == 1 and Comm.stats.received == 1 and Comm.stats.invalid == beforeInvalid)
        -- Advance past CACHE_TTL so no earlier assemblies interfere, then verify all 1024 slots are free
        now = now + 130
        for i = 1, 1024 do
            Comm:OnAddonMessage('OLDKRKN', 'GF2^QUERY^99-' .. i .. '-1^1^2^' .. string.rep('41', 80), 'GUILD', 'FreeSlot' .. i)
        end
        assert(Comm.stats.invalid == beforeInvalid, 'rejected out-of-order assembly leaked a slot')
        '''
    )


def test_seen_senders_guild_reset_and_version_updates():
    lua = LuaRuntime(unpack_returned_tuples=True)
    lua.execute(
        '''
        now = 1000
        serverNow = 1700000000
        currentGuild = 'Kraken'
        function GetTime() return now end
        function GetServerTime() return serverNow end
        function IsInGuild() return currentGuild ~= '' end
        function GetGuildInfo() return currentGuild ~= '' and currentGuild or nil end
        function GetRealmName() return 'Forever' end
        function strsplit(sep, s)
            local out = {}
            local start = 1
            while true do
                local idx = s:find(sep, start, true)
                if not idx then
                    out[#out + 1] = s:sub(start)
                    break
                end
                out[#out + 1] = s:sub(start, idx - 1)
                start = idx + #sep
            end
            return unpack(out)
        end
        function UnitName() return 'Alice' end
        function CreateFrame()
            local f = { scripts = {} }
            function f:RegisterEvent() end
            function f:SetScript(name, fn) self.scripts[name] = fn end
            return f
        end
        C_ChatInfo = { RegisterAddonMessagePrefix = function() return true end }
        addonChangedEvents = 0
        OldKraken = {
            Print = function() end,
            Fire = function(_, ev) if ev == 'ROSTER_ADDON_CHANGED' then addonChangedEvents = addonChangedEvents + 1 end end,
        }
        '''
    )
    lua.execute(COMM)
    lua.execute(
        '''
        local Comm = OldKraken.Communication
        Comm.ready = true

        -- First message from Peer1 records presence; repeat messages hit seenSenders without re-firing; OKP^HERE^ updates version
        Comm:OnAddonMessage('OLDKRKN', 'OKP^HERE^0.5.6', 'GUILD', 'Peer1')
        assert(Comm:HasRosterAddon('Peer1') and Comm:GetRosterVersion('Peer1') == '0.5.6')
        local countAfterFirst = addonChangedEvents
        Comm:OnAddonMessage('OLDKRKN', 'OKP^HERE^0.5.7', 'GUILD', 'Peer1')
        assert(Comm:GetRosterVersion('Peer1') == '0.5.7', 'OKP^HERE version update must bypass seenSenders cache')
        assert(addonChangedEvents == countAfterFirst + 1)

        -- Leave guild -> rejoin OtherGuild: seenSenders must clear so Peer1 re-triggers ROSTER_ADDON_CHANGED
        currentGuild = ''
        Comm:OnAddonMessage('OLDKRKN', 'OKP^HERE^0.5.7', 'GUILD', 'Peer1')
        assert(not Comm:HasRosterAddon('Peer1'))
        currentGuild = 'OtherGuild'
        local beforeRejoin = addonChangedEvents
        Comm:OnAddonMessage('OLDKRKN', 'OKP^HERE^0.5.7', 'GUILD', 'Peer1')
        assert(Comm:HasRosterAddon('Peer1') and addonChangedEvents > beforeRejoin, 'seenSenders must reset on guild switch')
        '''
    )


def test_workshop_sync_suppresses_duplicate_relay_wridx():
    lua = LuaRuntime(unpack_returned_tuples=True)
    lua.execute(
        '''
        now=100; serverNow=1700000000; outgoing={}; handlers={}; ticker=nil
        OldKraken={DB={},Communication={queue={},part1Filters={}},WorkshopRecipes={}}
        function UnitName() return 'Alice','Realm' end
        function GetGuildInfo() return 'Guild' end
        function GetRealmName() return 'TestRealm' end
        function GetServerTime() return serverNow end
        function GetTime() return now end
        function CreateFrame()
            return {RegisterEvent=function() end,SetScript=function(_,_,fn) eventHandler=fn end}
        end
        C_Timer={NewTicker=function(_,fn) ticker=fn end}
        function OldKraken.Communication:RegisterHandler(kind,fn) handlers[kind]=fn end
        function OldKraken.Communication:SendProtocol(kind,payload)
            outgoing[#outgoing+1]={kind=kind,payload=payload}
            return true
        end
        function OldKraken.WorkshopRecipes:ExportSnapshot()
            return 7, {{recipe=1,item=2,profession=171,seen=serverNow,name='R',product='P'}}
        end
        function OldKraken.WorkshopRecipes:ExportSnapshotMeta()
            return 7, 1
        end
        function OldKraken.WorkshopRecipes:ValidateSnapshotRecord(r)
            return type(r)=='table' and type(r.recipe)=='number'
        end
        function OldKraken.WorkshopRecipes:ImportSnapshot() return true end
        '''
    )
    lua.execute(GF)
    lua.execute(SYNC)
    lua.execute(
        '''
        eventHandler()
        local scope = OldKraken.DB.workshop.guilds['TestRealm\\001Guild']
        scope.recipeDirectSnapshots['Crafter1 Realm'] = {
            rev = 10,
            records = {{recipe=1,item=2,profession=171,seen=serverNow,name='R',product='P'}}
        }
        scope.recipeDirectSnapshots['Crafter2 Realm'] = {
            rev = 10,
            records = {{recipe=1,item=2,profession=171,seen=serverNow,name='R',product='P'}}
        }
        handlers.WRQ('Bob Realm', 'req', '')

        -- 1. Stale relay WRIDX (rev=5 < ourRev=10) must NOT suppress
        handlers.WRIDX('Relay1 Realm', 'idx', OldKraken.GroupFinder._pack({'Bob Realm', 'Crafter1 Realm', '5', '1'}))
        -- 2. Single valid relay WRIDX (rev=10) must NOT suppress alone (failover backup preserved)
        handlers.WRIDX('Relay1 Realm', 'idx', OldKraken.GroupFinder._pack({'Bob Realm', 'Crafter1 Realm', '10', '1'}))
        -- 3. Second distinct relayer (rev=10) suppresses queued relay WRIDX for Crafter1 Realm
        handlers.WRIDX('Relay2 Realm', 'idx', OldKraken.GroupFinder._pack({'Bob Realm', 'Crafter1 Realm', '10', '1'}))
        -- 4. Direct owner WRIDX (rev=10) suppresses queued relay WRIDX for Crafter2 Realm immediately
        handlers.WRIDX('Crafter2 Realm', 'idx', OldKraken.GroupFinder._pack({'Bob Realm', 'Crafter2 Realm', '10', '1'}))

        ticker(); ticker(); ticker()
        local sent = {}
        for _, p in ipairs(outgoing) do
            if p.kind == 'WRIDX' then
                local f = OldKraken.GroupFinder._unpackFields(p.payload, 4)
                sent[#sent+1] = f[2]
            end
        end
        assert(#sent == 1 and sent[1] == 'Alice Realm', 'expected only own WRIDX after 2-relay/direct suppression, got ' .. tostring(#sent))

        -- Verify stale + 1-relay alone keeps relay WRIDX alive for failover
        outgoing = {}; now = now + 70
        handlers.WRQ('Carol Realm', 'req', '')
        handlers.WRIDX('Relay1 Realm', 'idx', OldKraken.GroupFinder._pack({'Carol Realm', 'Crafter1 Realm', '10', '1'}))
        ticker(); ticker(); ticker()
        local sent2 = {}
        for _, p in ipairs(outgoing) do
            if p.kind == 'WRIDX' then
                local f = OldKraken.GroupFinder._unpackFields(p.payload, 4)
                sent2[f[2]] = true
            end
        end
        assert(sent2['Alice Realm'] and sent2['Crafter1 Realm'], 'single relayer must not suppress backup WRIDX')
        '''
    )


def test_group_finder_people_party_only_and_index_reuse():
    ui = runpy.run_path(str(ROOT / 'tests/test_ui_smoke.py'))['lua']
    ui.execute(
        '''
        local finder = OldKraken.GroupFinder
        local rosterScans = 0
        local guildCount = 1
        local online = false
        local inGroup = false
        local partyUnits = {}
        GetNumGuildMembers = function()
            rosterScans = rosterScans + 1
            return guildCount
        end
        GetGuildRosterInfo = function()
            if guildCount == 0 then return nil end
            return 'Remote-Realm', nil, nil, 60, nil, nil, nil, nil, online, nil, 'WARRIOR'
        end
        IsInRaid = function() return false end
        IsInGroup = function() return inGroup end
        local origUnitName = UnitName
        UnitName = function(unit)
            if unit == 'player' then return 'Me', 'Realm' end
            if partyUnits[unit] then return partyUnits[unit][1], partyUnits[unit][2] end
            return nil
        end
        UnitClass = function(unit)
            if unit == 'player' then return 'Priest', 'PRIEST' end
            if partyUnits[unit] then return 'Mage', 'MAGE' end
            return nil
        end
        UnitLevel = function(unit)
            if unit == 'player' or partyUnits[unit] then return 60 end
            return 0
        end
        UnitIsConnected = function(unit)
            if unit == 'player' or partyUnits[unit] then return true end
            return false
        end

        local key = 'Remote Realm\\001g1'
        finder.groups[key] = {
            id='g1', owner='Remote Realm', title='Test', category='quest', dungeon='',
            role='dps', maxSize=5, minLevel=1, maxLevel=60, description='',
            members={'Remote Realm'}, closed=false, seenAt=GetTime()
        }
        finder:Show()
        assert(rosterScans >= 1, 'initial Show must scan guild roster')
        local afterShow = rosterScans
        assert(not finder:IsGroupHiddenByOfflineOwner(key, finder.groups[key]))
        OldKrakenGroupFinderFrame:Hide()

        local peopleFrame
        for _, f in ipairs(createdFrames or {}) do
            if rawget(f, 'events') and f.events.GUILD_ROSTER_UPDATE and f.events.GROUP_ROSTER_UPDATE and f.scripts and f.scripts.OnEvent then
                peopleFrame = f
                break
            end
        end
        assert(peopleFrame, 'peopleEvents frame not found')

        -- 1. Join Party A with Remote-Realm (offline in guild, connected in party) + GuestA Realm -> party-only update (no full guild rescan)
        inGroup = true
        partyUnits = { party1 = {'Remote', 'Realm'}, party2 = {'GuestA', 'Realm'} }
        peopleFrame.scripts.OnEvent(peopleFrame, 'GROUP_ROSTER_UPDATE')
        assert(rosterScans == afterShow, 'GROUP_ROSTER_UPDATE must not rescan full guild roster')
        local savedNow = GetTime()
        GetTime = function() return savedNow + 305 end
        assert(not finder:IsGroupHiddenByOfflineOwner(key, finder.groups[key]), 'connected party member must override offline guild status')

        -- 2. Leave Party A -> partyPeople cleared, Remote-Realm falls back to guild offline status cleanly
        inGroup = false
        partyUnits = {}
        peopleFrame.scripts.OnEvent(peopleFrame, 'GROUP_ROSTER_UPDATE')
        assert(rosterScans == afterShow)
        GetTime = function() return savedNow + 620 end
        assert(finder:IsGroupHiddenByOfflineOwner(key, finder.groups[key]), 'stale partyPeople must be cleared on group leave')

        -- 3. Switch to Party B -> GuestB replaces GuestA without guild rescan
        inGroup = true
        partyUnits = { party1 = {'GuestB', 'Realm'} }
        peopleFrame.scripts.OnEvent(peopleFrame, 'GROUP_ROSTER_UPDATE')
        assert(rosterScans == afterShow)

        -- 4. Leave guild -> GUILD_ROSTER_UPDATE with 0 members resets guildRosterLoaded so Remote Realm is no longer considered confirmed offline
        guildCount = 0
        peopleFrame.scripts.OnEvent(peopleFrame, 'GUILD_ROSTER_UPDATE')
        assert(rosterScans == afterShow + 1)
        assert(not finder:IsGroupHiddenByOfflineOwner(key, finder.groups[key]), 'leaving guild must clear confirmed offline guild state')

        -- 5. Rapid burst of GUILD_ROSTER_UPDATE / GROUP_ROSTER_UPDATE with C_Timer.After coalesces scans without losing final leave state
        local origAfter = C_Timer and C_Timer.After
        local queuedTimers = {}
        C_Timer = C_Timer or {}
        C_Timer.After = function(delay, fn) queuedTimers[#queuedTimers + 1] = {delay = delay, fn = fn} end
        guildCount = 1
        local burstNow = savedNow + 700
        GetTime = function() return burstNow end
        peopleFrame.scripts.OnEvent(peopleFrame, 'GUILD_ROSTER_UPDATE')
        local baseScans = rosterScans
        for _ = 1, 10 do
            burstNow = burstNow + 0.05
            peopleFrame.scripts.OnEvent(peopleFrame, 'GUILD_ROSTER_UPDATE')
        end
        assert(rosterScans == baseScans, 'rapid GUILD_ROSTER_UPDATE burst must coalesce')
        local batch = queuedTimers; queuedTimers = {}
        for _, item in ipairs(batch) do item.fn() end
        assert(rosterScans == baseScans + 1, 'deferred GUILD_ROSTER_UPDATE must run once after burst')

        inGroup = true
        partyUnits = { party1 = {'Remote', 'Realm'} }
        burstNow = burstNow + 5
        peopleFrame.scripts.OnEvent(peopleFrame, 'GROUP_ROSTER_UPDATE')
        assert(not finder:IsGroupHiddenByOfflineOwner(key, finder.groups[key]))
        inGroup = false
        partyUnits = {}
        for _ = 1, 10 do
            burstNow = burstNow + 0.02
            peopleFrame.scripts.OnEvent(peopleFrame, 'GROUP_ROSTER_UPDATE')
        end
        burstNow = burstNow + 1
        local batch2 = queuedTimers; queuedTimers = {}
        for _, item in ipairs(batch2) do item.fn() end
        GetTime = function() return savedNow + 1050 end
        assert(finder:IsGroupHiddenByOfflineOwner(key, finder.groups[key]), 'final party leave in burst must be applied by deferred timer')

        -- 6. Overlapping party + full timers: if full runs first, stale party timer skips redundant scan
        local perfCounts = {}
        local origPerfEnabled = OldKraken.perfEnabled
        local origDebugProfilestop = debugprofilestop
        local origPerfRecord = OldKraken.PerfRecord
        OldKraken.perfEnabled = true
        debugprofilestop = function() return 0 end
        OldKraken.PerfRecord = function(_, label) perfCounts[label] = (perfCounts[label] or 0) + 1 end
        burstNow = savedNow + 1060
        GetTime = function() return burstNow end
        peopleFrame.scripts.OnEvent(peopleFrame, 'GUILD_ROSTER_UPDATE')
        queuedTimers = {}
        local fullBefore = perfCounts['gf.people.full'] or 0
        local partyBefore = perfCounts['gf.people.party'] or 0
        burstNow = burstNow + 0.1
        peopleFrame.scripts.OnEvent(peopleFrame, 'GROUP_ROSTER_UPDATE') -- queues party timer
        peopleFrame.scripts.OnEvent(peopleFrame, 'GUILD_ROSTER_UPDATE') -- queues full timer
        assert(#queuedTimers == 2, 'expected 2 timers, got ' .. tostring(#queuedTimers))
        local partyTimerFn, fullTimerFn = queuedTimers[1].fn, queuedTimers[2].fn
        queuedTimers = {}
        fullTimerFn()
        assert((perfCounts['gf.people.full'] or 0) == fullBefore + 1, 'full timer must record gf.people.full')
        partyTimerFn()
        assert((perfCounts['gf.people.party'] or 0) == partyBefore, 'stale party timer must skip after newer full scan')
        OldKraken.perfEnabled = origPerfEnabled
        debugprofilestop = origDebugProfilestop
        OldKraken.PerfRecord = origPerfRecord
        C_Timer.After = origAfter
        '''
    )


def test_workshop_sync_multi_provider_backup_failover():
    lua = LuaRuntime(unpack_returned_tuples=True)
    lua.execute(
        '''
        now=100; serverNow=1700000000; outgoing={}; handlers={}; ticker=nil
        imports = {}
        OldKraken={DB={},Communication={queue={},part1Filters={}},WorkshopRecipes={}}
        function UnitName() return 'ClientA','Realm' end
        function GetGuildInfo() return 'Guild' end
        function GetRealmName() return 'TestRealm' end
        function GetServerTime() return serverNow end
        function GetTime() return now end
        function CreateFrame()
            return {RegisterEvent=function() end,SetScript=function(_,_,fn) eventHandler=fn end}
        end
        C_Timer={NewTicker=function(_,fn) ticker=fn end}
        function OldKraken.Communication:RegisterHandler(kind,fn) handlers[kind]=fn end
        function OldKraken.Communication:SendProtocol(kind,payload)
            outgoing[#outgoing+1]={kind=kind,payload=payload}
            return true
        end
        function OldKraken.WorkshopRecipes:ExportSnapshot() return 1, {} end
        function OldKraken.WorkshopRecipes:ExportSnapshotMeta() return 1, 0 end
        function OldKraken.WorkshopRecipes:ValidateSnapshotRecord(r)
            return type(r)=='table' and type(r.recipe)=='number'
        end
        function OldKraken.WorkshopRecipes:ImportSnapshot(owner, recs)
            imports[#imports+1] = {owner=owner, count=#recs, first=recs[1] and recs[1].name}
            return true
        end
        '''
    )
    lua.execute(GF)
    lua.execute(SYNC)
    lua.execute(
        '''
        eventHandler()
        local function drainGets()
            local res = {}
            for _, p in ipairs(outgoing) do
                if p.kind == 'WRGET' then
                    local f = OldKraken.GroupFinder._unpackFields(p.payload, 3)
                    res[#res+1] = {target=f[1], owner=f[2], rev=f[3]}
                end
            end
            outgoing = {}
            return res
        end

        -- Scenario 1: B and D both announce WRIDX for C; B sends page 1 of 2 and then stalls.
        -- A retries B once at +45s, then switches to D automatically without waiting 180s or 600s WRQ.
        handlers.WRIDX('RelayB Realm', 'idx', OldKraken.GroupFinder._pack({'ClientA Realm', 'OwnerC Realm', '10', '2'}))
        handlers.WRIDX('RelayD Realm', 'idx', OldKraken.GroupFinder._pack({'ClientA Realm', 'OwnerC Realm', '11', '2'}))
        ticker()
        local gets = drainGets()
        assert(#gets == 1 and gets[1].target == 'RelayB Realm' and gets[1].rev == '10')

        -- B delivers page 1 of 2 (resets stalledAttempts to 0), then stops responding
        local bPage1 = OldKraken.GroupFinder._pack({'ClientA Realm', 'OwnerC Realm', '10', '1', '2', '1', '2', '171', serverNow, 'FromB1', 'Prod', 'L'})
        handlers.WRPAGE('RelayB Realm', 'p', bPage1)
        now = now + 45
        ticker()
        gets = drainGets()
        assert(#gets == 1 and gets[1].target == 'RelayB Realm', 'first stalled retry must target RelayB')

        now = now + 45
        ticker()
        gets = drainGets()
        assert(#gets == 1 and gets[1].target == 'RelayB Realm', 'second stalled retry after progress reset must target RelayB')

        -- After MAX_STALL_ATTEMPTS (2) without progress from B, A switches to D (rev=11) immediately
        now = now + 45
        ticker()
        gets = drainGets()
        assert(#gets == 1 and gets[1].target == 'RelayD Realm' and gets[1].rev == '11', 'must fail over to stored backup RelayD')

        -- B recovers late and sends page 2 for rev=10 -> must be ignored without corrupting D's transfer
        local bPage2 = OldKraken.GroupFinder._pack({'ClientA Realm', 'OwnerC Realm', '10', '2', '2', '2', '3', '171', serverNow, 'FromB2', 'Prod', 'L'})
        handlers.WRPAGE('RelayB Realm', 'p', bPage2)
        assert(#imports == 0)

        -- D completes transfer -> single clean import, and late WRPAGE from B/D causes no duplicate import
        local dPage1 = OldKraken.GroupFinder._pack({'ClientA Realm', 'OwnerC Realm', '11', '1', '2', '1', '2', '171', serverNow, 'FromD1', 'Prod', 'L'})
        local dPage2 = OldKraken.GroupFinder._pack({'ClientA Realm', 'OwnerC Realm', '11', '2', '2', '2', '3', '171', serverNow, 'FromD2', 'Prod', 'L'})
        handlers.WRPAGE('RelayD Realm', 'p', dPage1)
        handlers.WRPAGE('RelayD Realm', 'p', dPage2)
        assert(#imports == 1 and imports[1].count == 2 and imports[1].first == 'FromD1')
        handlers.WRPAGE('RelayB Realm', 'p', bPage2)
        handlers.WRPAGE('RelayD Realm', 'p', dPage2)
        assert(#imports == 1, 'late pages must not trigger duplicate import')

        -- Scenario 2: Both B and D are unavailable -> controlled cleanup allows fresh retry when D returns
        imports = {}
        handlers.WRIDX('RelayB Realm', 'idx', OldKraken.GroupFinder._pack({'ClientA Realm', 'OwnerE Realm', '12', '1'}))
        handlers.WRIDX('RelayD Realm', 'idx', OldKraken.GroupFinder._pack({'ClientA Realm', 'OwnerE Realm', '12', '1'}))
        ticker(); assert(drainGets()[1].target == 'RelayB Realm')
        now = now + 45; ticker(); assert(drainGets()[1].target == 'RelayB Realm')
        now = now + 45; ticker(); assert(drainGets()[1].target == 'RelayD Realm')
        now = now + 45; ticker(); assert(drainGets()[1].target == 'RelayD Realm')
        now = now + 45; ticker(); assert(#drainGets() == 0, 'exhausted providers must clear incoming cleanly')

        -- Exhausting all backups schedules a bounded recovery WRQ (60s instead of waiting 600s)
        local function countWRQ()
            local n = 0
            for _, p in ipairs(outgoing) do if p.kind == 'WRQ' then n = n + 1 end end
            outgoing = {}
            return n
        end
        assert(countWRQ() == 0)
        now = now + 59; ticker(); assert(countWRQ() == 0, 'recovery WRQ must respect 60s cooldown')
        now = now + 1; ticker(); assert(countWRQ() == 1, 'recovery WRQ must fire after 60s')

        -- Fresh WRIDX from RelayD after recovery succeeds cleanly
        handlers.WRIDX('RelayD Realm', 'idx', OldKraken.GroupFinder._pack({'ClientA Realm', 'OwnerE Realm', '12', '1'}))
        ticker()
        gets = drainGets()
        assert(#gets == 1 and gets[1].target == 'RelayD Realm')
        handlers.WRPAGE('RelayD Realm', 'p', OldKraken.GroupFinder._pack({'ClientA Realm', 'OwnerE Realm', '12', '1', '1', '5', '6', '171', serverNow, 'FromE', 'Prod', 'L'}))
        assert(#imports == 1 and imports[1].owner == 'OwnerE Realm')

        -- Scenario 3: Duplicate replay of already-received part must NOT postpone failover when backup D is available
        imports = {}
        handlers.WRIDX('RelayB Realm', 'idx', OldKraken.GroupFinder._pack({'ClientA Realm', 'OwnerF Realm', '20', '2'}))
        handlers.WRIDX('RelayD Realm', 'idx', OldKraken.GroupFinder._pack({'ClientA Realm', 'OwnerF Realm', '20', '2'}))
        ticker(); assert(drainGets()[1].target == 'RelayB Realm')
        local fB1 = OldKraken.GroupFinder._pack({'ClientA Realm', 'OwnerF Realm', '20', '1', '2', '1', '2', '171', serverNow, 'DupB1', 'Prod', 'L'})
        handlers.WRPAGE('RelayB Realm', 'p', fB1)
        -- Replay part 1 repeatedly while retries time out -> must not reset stalledAttempts or block failover
        now = now + 20; handlers.WRPAGE('RelayB Realm', 'p', fB1)
        now = now + 25; ticker(); assert(drainGets()[1].target == 'RelayB Realm')
        now = now + 20; handlers.WRPAGE('RelayB Realm', 'p', fB1)
        now = now + 25; ticker(); assert(drainGets()[1].target == 'RelayB Realm')
        now = now + 20; handlers.WRPAGE('RelayB Realm', 'p', fB1)
        now = now + 25; ticker()
        gets = drainGets()
        assert(#gets == 1 and gets[1].target == 'RelayD Realm', 'duplicate replay must not postpone failover to RelayD')
        local fD1 = OldKraken.GroupFinder._pack({'ClientA Realm', 'OwnerF Realm', '20', '1', '2', '1', '2', '171', serverNow, 'CleanD1', 'Prod', 'L'})
        local fD2 = OldKraken.GroupFinder._pack({'ClientA Realm', 'OwnerF Realm', '20', '2', '2', '2', '3', '171', serverNow, 'CleanD2', 'Prod', 'L'})
        handlers.WRPAGE('RelayD Realm', 'p', fD1)
        handlers.WRPAGE('RelayD Realm', 'p', fD2)
        assert(#imports == 1 and imports[1].owner == 'OwnerF Realm' and imports[1].count == 2 and imports[1].first == 'CleanD1')
        '''
    )


def test_comm_traffic_counters_and_commands():
    for lang in ('ukUA', 'enUS'):
        lua = LuaRuntime(unpack_returned_tuples=True)
        lua.globals()._lang = lang
        lua.execute(
            '''
            now = 1000
            serverNow = 1700000000
            printed = {}
            function print(...)
                local parts = {}
                for i = 1, select('#', ...) do parts[#parts + 1] = tostring(select(i, ...)) end
                printed[#printed + 1] = table.concat(parts, ' ')
            end
            function GetTime() return now end
            function GetServerTime() return serverNow end
            function IsInGuild() return true end
            function GetGuildInfo() return 'Kraken' end
            function UnitName() return 'Alice' end
            function CreateFrame()
                local f = { scripts = {} }
                function f:RegisterEvent() end
                function f:SetScript(name, fn) self.scripts[name] = fn end
                return f
            end
            sendResult = 0
            sentMessages = {}
            Enum = { SendAddonMessageResult = { Success = 0, AddonMessageThrottle = 3 } }
            C_ChatInfo = {
                RegisterAddonMessagePrefix = function() return true end,
                SendAddonMessage = function(prefix, msg, chan)
                    if sendResult == 0 then sentMessages[#sentMessages + 1] = {prefix, msg, chan} end
                    return sendResult
                end
            }
            OldKraken = {}
            '''
        )
        lua.execute(LOCALE)
        lua.execute('OldKraken.InitializeLocale({ settings = { language = _lang } })')
        lua.execute(COMM)
        lua.execute(
            '''
            local Comm = OldKraken.Communication
            Comm.ready = true
            assert(Comm:RegisterHandler('WKPROF', function() end))
            Comm.part1Filters.WRPAGE = function() return false end

            -- 1. Multi-fragment TX (WKPROF): 1 logical, 2 fragments, 1 dedup, 1 throttle retry
            local payload = string.rep('A', 100)
            assert(Comm:SendProtocol('WKPROF', payload))
            assert(Comm:SendProtocol('WKPROF', payload)) -- deduplicated before queue
            sendResult = 3
            Comm:Pump() -- throttle retry
            sendResult = 0
            now = now + 65
            while #Comm.queue > 0 do Comm:Pump() end

            local txBucket = Comm.traffic.byKind.WKPROF
            assert(txBucket.txLogical == 1, 'expected 1 logical WKPROF')
            assert(txBucket.txDedup == 1, 'expected 1 dedup WKPROF')
            assert(txBucket.txRetries == 1, 'expected 1 retry WKPROF')
            assert(txBucket.txFrags == 2, 'expected 2 fragments WKPROF')
            assert(txBucket.txBytes == #sentMessages[1][2] + #sentMessages[2][2])

            -- 2. RX: deliver both WKPROF fragments + replay fragment 1 (rxDedup)
            Comm:OnAddonMessage(sentMessages[1][1], sentMessages[1][2], sentMessages[1][3], 'Peer1')
            Comm:OnAddonMessage(sentMessages[2][1], sentMessages[2][2], sentMessages[2][3], 'Peer1')
            Comm:OnAddonMessage(sentMessages[1][1], sentMessages[1][2], sentMessages[1][3], 'Peer1')
            assert(txBucket.rxFrags == 3 and txBucket.rxLogical == 1 and txBucket.rxDedup == 1)

            -- 3. Filtered RX (WRPAGE part1Filter=false) -> part 1 is rxFiltered, replayed part 1 is rxDedup, part 2 is rxFilteredTail
            local wrPart1 = 'GF2^WRPAGE^1-1-1^1^2^' .. string.rep('41', 80)
            local wrPart2 = 'GF2^WRPAGE^1-1-1^2^2^' .. string.rep('41', 10)
            Comm:OnAddonMessage('OLDKRKN', wrPart1, 'GUILD', 'Peer2')
            Comm:OnAddonMessage('OLDKRKN', wrPart1, 'GUILD', 'Peer2')
            Comm:OnAddonMessage('OLDKRKN', wrPart2, 'GUILD', 'Peer2')
            assert(Comm.traffic.byKind.WRPAGE.rxFiltered == 1 and Comm.traffic.byKind.WRPAGE.rxDedup == 1 and Comm.traffic.byKind.WRPAGE.rxFilteredTail == 1)
            Comm:OnAddonMessage('OLDKRKN', 'GF2^BADKIND^1-1-1^1^1^41', 'GUILD', 'Peer2')
            assert(Comm.traffic.byKind.INVALID.rxDropped == 1)

            -- 4. OKP control messages and /okr comm traffic [reset]
            Comm:OnAddonMessage('OLDKRKN', 'OKP^HERE^0.5.7', 'GUILD', 'Peer3')
            assert(Comm.traffic.byKind.OKP_HERE.rxLogical == 1 and Comm.traffic.byKind.OKP_HERE.rxFrags == 1)
            assert(Comm:HandleCommand('comm traffic') == true)
            local out = table.concat(printed, '\\n')
            assert(out:find('TX: queued=', 1, true) and out:find('RX: handled=', 1, true) and out:find('tail=1', 1, true))
            assert(out:find('WKPROF: txQ=1 txFrag=2', 1, true))
            assert(Comm:HandleCommand('comm traffic reset') == true)
            assert(next(Comm.traffic.byKind) == nil)

            -- 5. txDropReasons breakdown (targetOffline, overflow, noGuild, guildChanged, sendError)
            printed = {}
            -- 5a. WRPAGE WHISPER TargetOffline
            Comm:OnAddonMessage('OLDKRKN', 'OKP^HERE^0.5.8-alpha.2', 'GUILD', 'PeerOff')
            local origSend = C_ChatInfo.SendAddonMessage
            C_ChatInfo.SendAddonMessage = function(_, _, ch)
                if ch == 'WHISPER' then return 12 end
                return 0
            end
            assert(Comm:SendProtocol('WRPAGE', 'page-data', 'PeerOff', nil, 'PeerOff') == true)
            now = now + 2; Comm:Pump()
            assert(Comm.traffic.byKind.WRPAGE.txDrops == 1)
            assert(Comm.traffic.byKind.WRPAGE.txDropReasons.targetOffline == 1)

            -- 5a-enum. Explicit Enum.SendAddonMessageResult.TargetOffline takes precedence over numeric 12
            Enum.SendAddonMessageResult.TargetOffline = 42
            C_ChatInfo.SendAddonMessage = function(_, _, ch)
                if ch == 'WHISPER' then return 42 end
                return 0
            end
            assert(Comm:SendProtocol('WRPAGE', 'page-data-2', 'PeerOff', nil, 'PeerOff') == true)
            now = now + 2; Comm:Pump()
            assert(Comm.traffic.byKind.WRPAGE.txDrops == 2)
            assert(Comm.traffic.byKind.WRPAGE.txDropReasons.targetOffline == 2)
            Enum.SendAddonMessageResult.TargetOffline = nil

            -- 5b. noGuild via QueueMessage
            local origGuild = GetGuildInfo
            GetGuildInfo = function() return nil end
            assert(Comm:QueueMessage('GF2^QUERY^1-1-2^1^1^41') == false)
            assert(Comm.traffic.byKind.QUERY.txDrops == 1)
            assert(Comm.traffic.byKind.QUERY.txDropReasons.noGuild == 1)
            GetGuildInfo = origGuild

            -- 5c. guildChanged while queued
            assert(Comm:SendProtocol('WRGET', 'req-data', 'PeerOff', nil, 'PeerOff') == true)
            GetGuildInfo = function() return 'OtherGuild' end
            now = now + 2; Comm:Pump()
            assert(Comm.traffic.byKind.WRGET.txDrops == 1)
            assert(Comm.traffic.byKind.WRGET.txDropReasons.guildChanged == 1)
            GetGuildInfo = origGuild

            -- 5d. sendError after MAX_ERROR_ATTEMPTS (5)
            C_ChatInfo.SendAddonMessage = function() return 9 end
            assert(Comm:SendProtocol('WKQUERY', '') == true)
            for _ = 1, 5 do now = now + 100; Comm:Pump() end
            assert(Comm.traffic.byKind.WKQUERY.txDrops == 1)
            assert(Comm.traffic.byKind.WKQUERY.txDropReasons.sendError == 1)
            C_ChatInfo.SendAddonMessage = origSend

            -- 5e. overflow via queue full
            for i = 1, 4096 do Comm.queue[i] = { message = 'x', attempts = 0 } end
            local okOverflow, errOverflow = Comm:SendProtocol('WRIDX', 'idx')
            assert(not okOverflow and errOverflow == 'queue full')
            assert(Comm.traffic.byKind.WRIDX.txDrops == 1)
            assert(Comm.traffic.byKind.WRIDX.txDropReasons.overflow == 1)
            for i = #Comm.queue, 1, -1 do Comm.queue[i] = nil end

            -- 5f. targetError (non-offline WHISPER error, e.g. TargetRequired = 6) and tooLong
            Comm:OnAddonMessage('OLDKRKN', 'OKP^HERE^0.5.8-alpha.2', 'GUILD', 'PeerOff')
            C_ChatInfo.SendAddonMessage = function(_, _, ch)
                if ch == 'WHISPER' then return 6 end
                return 0
            end
            assert(Comm:SendProtocol('WRGET', 'req-2', 'PeerOff', nil, 'PeerOff') == true)
            now = now + 2; Comm:Pump()
            assert(Comm.traffic.byKind.WRGET.txDrops == 2)
            assert(Comm.traffic.byKind.WRGET.txDropReasons.targetError == 1)
            C_ChatInfo.SendAddonMessage = origSend

            local longMsg = 'GF2^SYNC^1-1-3^1^1^' .. string.rep('A', 230)
            local okLong, errLong = Comm:QueueMessage(longMsg)
            assert(not okLong and errLong == 'tooLong')
            assert(Comm.traffic.byKind.SYNC.txDrops == 1)
            assert(Comm.traffic.byKind.SYNC.txDropReasons.tooLong == 1)

            -- Invariant: txDrops == sum(txDropReasons) for every kind
            for kind, b in pairs(Comm.traffic.byKind) do
                local sumReasons = 0
                for _, cnt in pairs(b.txDropReasons or {}) do sumReasons = sumReasons + cnt end
                assert(b.txDrops == sumReasons, 'txDrops must equal sum of txDropReasons for ' .. tostring(kind))
            end

            assert(Comm:HandleCommand('comm traffic') == true)
            local dropOut = table.concat(printed, '\\n')
            assert(dropOut:find('TX drops:', 1, true), 'must print TX drops summary line')
            assert(dropOut:find('targetOffline=2', 1, true))
            assert(dropOut:find('targetError=1', 1, true))
            assert(dropOut:find('tooLong=1', 1, true))
            assert(dropOut:find('overflow=1', 1, true))
            assert(dropOut:find('noGuild=1', 1, true))
            assert(dropOut:find('guildChanged=1', 1, true))
            assert(dropOut:find('sendError=1', 1, true))
            assert(Comm:HandleCommand('comm traffic reset') == true)
            assert(next(Comm.traffic.byKind) == nil)
            '''
        )


def test_workshop_orders_worelay_suppression():
    mod = runpy.run_path(str(ROOT / 'tests/test_workshop_orders.py'))
    make_client = mod['client']
    tick = mod['tick']
    owner = make_client('Alice')
    relay = make_client('Bob')
    tick(owner); tick(relay)
    owner.execute('''
        OldKraken.WorkshopOrders:Show()
        pickOrderRecipe(OldKrakenWorkshopOrdersFrame.orderForm, 'Relay potion', 171, 0, 9004)
        click('Опублікувати')
        for k in pairs(OldKraken.DB.workshop.guilds['Realm\\001Guild'].orderOwners['Alice Mon']) do orderKey = k end
    ''')
    tick(owner)
    owner.execute('''
        for _, p in ipairs(outgoing) do
            if p[1] == 'WORDER' then worder_v1 = p[2] end
        end
    ''')
    worder_v1 = owner.globals().worder_v1
    assert worder_v1

    # Update an active order to produce rev=2 for relay suppression.
    owner.execute('''
        outgoing = {}
        local s=OldKraken.DB.workshop.guilds['Realm\\001Guild']
        s.orderOwners['Alice Mon'][orderKey].rev=2
        handlers.WOQUERY('Tester Mon','GUILD','')
    ''')
    tick(owner)
    owner.execute('''
        for _, p in ipairs(outgoing) do
            if p[1] == 'WORDER' then worder_v2 = p[2] end
        end
    ''')
    worder_v2 = owner.globals().worder_v2
    assert worder_v2

    relay.globals().worder_v1 = worder_v1
    relay.globals().worder_v2 = worder_v2
    relay.execute('''
        -- Bob receives direct rev=2 from Alice (cached in scope.orderRelays)
        handlers.WORDER('Alice Mon', 'GUILD', worder_v2)
        outgoing = {}

        -- 1. WOQUERY schedules relayDirty with jitter; does not fire immediately at +1s; stale WORELAY (rev=1 < cachedRev=2) must NOT suppress
        handlers.WOQUERY('Carol Mon', 'GUILD', '')
        handlers.WORELAY('Relay1 Mon', 'GUILD', worder_v1)
        handlers.WORELAY('Relay2 Mon', 'GUILD', worder_v1)
        clock = clock + 1; for _, f in ipairs(timers) do f() end
        local early = 0
        for _, p in ipairs(outgoing) do if p[1] == 'WORELAY' then early = early + 1 end end
        assert(early == 0, 'WORELAY must wait for jitter window before sending')
        clock = clock + 20; for _, f in ipairs(timers) do f() end
        local sent = 0
        for _, p in ipairs(outgoing) do if p[1] == 'WORELAY' then sent = sent + 1 end end
        assert(sent == 1, 'stale WORELAY must not suppress backup WORELAY')

        -- 2. Next WOQUERY cycle: 1 current WORELAY preserves backup; 2nd distinct WORELAY suppresses
        clock = clock + 35
        outgoing = {}
        handlers.WOQUERY('Dave Mon', 'GUILD', '')
        handlers.WORELAY('Relay1 Mon', 'GUILD', worder_v2)
        clock = clock + 20; for _, f in ipairs(timers) do f() end
        sent = 0
        for _, p in ipairs(outgoing) do if p[1] == 'WORELAY' then sent = sent + 1 end end
        assert(sent == 1, 'single current WORELAY must keep backup alive')

        clock = clock + 35
        outgoing = {}
        handlers.WOQUERY('Eve Mon', 'GUILD', '')
        handlers.WORELAY('Relay1 Mon', 'GUILD', worder_v2)
        handlers.WORELAY('Relay2 Mon', 'GUILD', worder_v2)
        clock = clock + 20; for _, f in ipairs(timers) do f() end
        sent = 0
        for _, p in ipairs(outgoing) do if p[1] == 'WORELAY' then sent = sent + 1 end end
        assert(sent == 0, 'two distinct current WORELAYs must suppress relayDirty')

        -- 3. Next WOQUERY cycle: Relay1 from previous cycle must NOT leak (relaySeen reset), and stale direct WORDER must NOT suppress
        clock = clock + 35
        outgoing = {}
        handlers.WOQUERY('Frank Mon', 'GUILD', '')
        handlers.WORDER('Alice Mon', 'GUILD', worder_v1)
        clock = clock + 20; for _, f in ipairs(timers) do f() end
        sent = 0
        for _, p in ipairs(outgoing) do if p[1] == 'WORELAY' then sent = sent + 1 end end
        assert(sent == 1, 'stale direct WORDER must NOT suppress relayDirty')

        -- 4. Current direct WORDER cancels immediately
        clock = clock + 35
        outgoing = {}
        handlers.WOQUERY('Frank2 Mon', 'GUILD', '')
        handlers.WORDER('Alice Mon', 'GUILD', worder_v2)
        clock = clock + 20; for _, f in ipairs(timers) do f() end
        sent = 0
        for _, p in ipairs(outgoing) do if p[1] == 'WORELAY' then sent = sent + 1 end end
        assert(sent == 0, 'direct WORDER must suppress relayDirty immediately')

        -- 5. cached.rev=1, observed.rev=2 (via newer WORELAY): two relays with rev=1 must NOT suppress cached rev=1
        handlers.WORDER('Alice Mon', 'GUILD', worder_v1) -- ensure cached is rev=1? Need fresh order where cached=1, observed=2
    ''')
    # Fresh order: cached=1 (direct v1), observed=2 (relayed v2) -> two rev=1 relays must NOT suppress
    alice3 = make_client('AliceThree')
    tick(alice3)
    alice3.execute('''
        OldKraken.WorkshopOrders:Show()
        pickOrderRecipe(OldKrakenWorkshopOrdersFrame.orderForm, 'Relay potion', 171, 0, 9004)
        click('Опублікувати')
        for k in pairs(OldKraken.DB.workshop.guilds['Realm\\001Guild'].orderOwners['AliceThree Mon']) do orderKey = k end
    ''')
    tick(alice3)
    alice3.execute("for _, p in ipairs(outgoing) do if p[1] == 'WORDER' then a3_v1 = p[2] end end")
    a3_v1 = alice3.globals().a3_v1
    alice3.execute('''
        outgoing = {}
        OldKraken.DB.workshop.guilds['Realm\\001Guild'].orderOwners['AliceThree Mon'][orderKey].rev=2
        handlers.WOQUERY('Tester Mon','GUILD','')
    ''')
    tick(alice3)
    alice3.execute("for _, p in ipairs(outgoing) do if p[1] == 'WORDER' then a3_v2 = p[2] end end")
    a3_v2 = alice3.globals().a3_v2

    relay_split = make_client('BobSplit')
    tick(relay_split)
    relay_split.globals().a3_v1 = a3_v1
    relay_split.globals().a3_v2 = a3_v2
    relay_split.execute('''
        handlers.WORDER('AliceThree Mon', 'GUILD', a3_v1) -- cached.rev = 1
        handlers.WORELAY('RelayX Mon', 'GUILD', a3_v2)   -- observed.rev = 2
        clock = clock + 35
        outgoing = {}
        handlers.WOQUERY('Ivan Mon', 'GUILD', '')
        handlers.WORELAY('Relay1 Mon', 'GUILD', a3_v1)
        handlers.WORELAY('Relay2 Mon', 'GUILD', a3_v1)
        clock = clock + 20; for _, f in ipairs(timers) do f() end
        local sent = 0
        for _, p in ipairs(outgoing) do if p[1] == 'WORELAY' then sent = sent + 1 end end
        assert(sent == 1, 'rev=1 relays must not suppress when observed.rev=2 even if cached.rev=1')
    ''')
    # 4. Newer WORELAY still updates observed even when relayDirty is active
    alice2 = make_client('AliceTwo')
    tick(alice2)
    alice2.execute('''
        OldKraken.WorkshopOrders:Show()
        pickOrderRecipe(OldKrakenWorkshopOrdersFrame.orderForm, 'Relay potion', 171, 0, 9004)
        click('Опублікувати')
        for k in pairs(OldKraken.DB.workshop.guilds['Realm\\001Guild'].orderOwners['AliceTwo Mon']) do orderKey = k end
    ''')
    tick(alice2)
    alice2.execute('''
        for _, p in ipairs(outgoing) do if p[1] == 'WORDER' then a2_v1 = p[2] end end
    ''')
    a2_v1 = alice2.globals().a2_v1
    alice2.execute('''
        outgoing = {}
        OldKraken.DB.workshop.guilds['Realm\\001Guild'].orderOwners['AliceTwo Mon'][orderKey].rev=2
        handlers.WOQUERY('Tester Mon','GUILD','')
    ''')
    tick(alice2)
    alice2.execute('''
        for _, p in ipairs(outgoing) do if p[1] == 'WORDER' then a2_v2 = p[2] end end
    ''')
    a2_v2 = alice2.globals().a2_v2
    relay.globals().a2_v1 = a2_v1
    relay.globals().a2_v2 = a2_v2
    relay.execute('''
        handlers.WORDER('AliceTwo Mon', 'GUILD', a2_v1)
        clock = clock + 35
        handlers.WOQUERY('Hank Mon', 'GUILD', '')
        handlers.WORELAY('Relay1 Mon', 'GUILD', a2_v2)
        local s = OldKraken.DB.workshop.guilds['Realm\\001Guild'].orderObserved
        local updated = false
        for _, o in pairs(s) do
            if o.owner == 'AliceTwo Mon' and o.status == 'open' and o.rev == 2 then updated = true end
        end
        assert(updated, 'newer WORELAY must still update observed')
    ''')


def test_workshop_orders_woresr_third_party_suppression_and_actor_query():
    mod = runpy.run_path(str(ROOT / 'tests/test_workshop_orders.py'))
    make_client = mod['client']
    relay = make_client('Bob')
    relay.execute('''
        local pack = OldKraken.GroupFinder._pack
        local orderId = '100-1'
        local matching = pack({ 'Alice Mon', orderId, 'Carol Mon', 'offer', '10', '0', 'ok', '2' })
        local wrongVersion = pack({ 'Alice Mon', orderId, 'Carol Mon', 'offer', '9', '0', 'ok', '2' })
        local lowerRev = pack({ 'Alice Mon', orderId, 'Carol Mon', 'offer', '10', '0', 'ok', '1' })

        -- 1. Receive WORESULT for Carol -> schedules WORESR relay
        outgoing = {}
        handlers.WORESULT('Alice Mon', 'GUILD', matching)

        -- Mismatched third-party WORESR (wrong version / lower rev) must NOT cancel queued relay
        handlers.WORESR('Dave Mon', 'GUILD', wrongVersion)
        handlers.WORESR('Eve Mon', 'GUILD', lowerRev)
        clock = clock + 25; for _, f in ipairs(timers) do f() end
        local sent = 0
        for _, p in ipairs(outgoing) do if p[1] == 'WORESR' then sent = sent + 1 end end
        assert(sent == 1, 'mismatched third-party WORESR must not suppress queued relay, got ' .. sent)

        -- 2. Re-queue via WOQUERY from Carol, then identical third-party WORESR cancels it
        clock = clock + 35
        outgoing = {}
        handlers.WOQUERY('Carol Mon', 'GUILD', '')
        handlers.WORESR('Dave Mon', 'GUILD', matching)
        clock = clock + 25; for _, f in ipairs(timers) do f() end
        sent = 0
        for _, p in ipairs(outgoing) do if p[1] == 'WORESR' then sent = sent + 1 end end
        assert(sent == 0, 'identical third-party WORESR must cancel queued relay, got ' .. sent)

        -- 3. Explicit WOQUERY from Carol right after (< 30s) MUST still reschedule WORESR
        clock = clock + 5
        outgoing = {}
        handlers.WOQUERY('Carol Mon', 'GUILD', '')
        clock = clock + 25; for _, f in ipairs(timers) do f() end
        sent = 0
        for _, p in ipairs(outgoing) do if p[1] == 'WORESR' then sent = sent + 1 end end
        assert(sent == 1, 'explicit WOQUERY from actor must still schedule WORESR, got ' .. sent)
    ''')


def test_workshop_recipes_first_open_perf_labels():
    mod = runpy.run_path(str(ROOT / 'tests/test_workshop_orders.py'))
    make_client = mod['client']
    c1 = make_client('Alice')
    c1.execute('''
        local profCalls = 0
        debugprofilestop = function() profCalls = profCalls + 1; return profCalls * 2.5 end
        OldKraken.perfEnabled = false
        OldKraken.perfStats = {}
        function OldKraken:PerfRecord(label) self.perfStats[label] = (self.perfStats[label] or 0) + 1 end
        OldKraken.WorkshopRecipes:Show()
        assert(profCalls == 0, 'debugprofilestop must not be called when perfEnabled is false')
        assert(OldKraken.perfStats['wk.recipes.show'] == nil)
    ''')
    c2 = make_client('Bob', embedded=True)
    c2.execute('''
        local profCalls = 0
        debugprofilestop = function() profCalls = profCalls + 1; return profCalls * 2.5 end
        OldKraken.perfEnabled = true
        OldKraken.perfStats = {}
        function OldKraken:PerfRecord(label, elapsedMs, itemCount)
            local s = self.perfStats[label] or { calls = 0, total = 0 }
            s.calls = s.calls + 1
            s.total = s.total + (elapsedMs or 0)
            self.perfStats[label] = s
        end
        OldKraken.WorkshopRecipes:Show()
        local s = OldKraken.perfStats
        assert(s['wk.ui.create'] and s['wk.ui.create'].calls == 1, 'must record wk.ui.create on first open')
        assert(s['wk.recipes.create'] and s['wk.recipes.create'].calls == 1, 'must record wk.recipes.create on first open')
        assert(s['wk.recipes.show'] and s['wk.recipes.show'].calls == 1, 'must record wk.recipes.show')
        assert(s['wk.recipes.render'] and s['wk.recipes.render'].calls >= 1, 'must record wk.recipes.render')
        assert(s['wk.recipes.render.filter'] and s['wk.recipes.render.filter'].calls >= 1, 'must record wk.recipes.render.filter')
        assert(s['wk.recipes.render.sort'] and s['wk.recipes.render.sort'].calls >= 1, 'must record wk.recipes.render.sort')
        assert(s['wk.recipes.render.rows'] and s['wk.recipes.render.rows'].calls >= 1, 'must record wk.recipes.render.rows')
        assert(s['wk.recipes.render.detail'] and s['wk.recipes.render.detail'].calls >= 1, 'must record wk.recipes.render.detail')
        assert(s['wk.recipes.rnd.show'] and s['wk.recipes.rnd.show'].calls == 1, 'must record wk.recipes.rnd.show')
        assert(s['wk.recipes.scan'] and s['wk.recipes.scan'].calls >= 1, 'must record wk.recipes.scan')
    ''')
    c3 = make_client('Carol', embedded=True)
    c3.execute('''
        local afterQueue = {}
        C_Timer.After = function(_, fn) afterQueue[#afterQueue + 1] = fn end
        OldKraken.perfEnabled = true
        OldKraken.perfStats = {}
        function OldKraken:PerfRecord(label, elapsedMs, itemCount)
            local s = self.perfStats[label] or { calls = 0, total = 0, items = 0 }
            s.calls = s.calls + 1
            s.total = s.total + (elapsedMs or 0)
            s.items = s.items + (itemCount or 0)
            self.perfStats[label] = s
        end
        debugprofilestop = function() return 10 end
        OldKraken.WorkshopRecipes:Show()
        for _, fn in ipairs(afterQueue) do fn() end
        afterQueue = {}
        OldKraken.perfStats = {}
        -- Fire 3 WORKSHOP_INDEX_CHANGED events in a burst -> 1st schedules timer, 2nd & 3rd coalesce
        OldKraken:Fire('WORKSHOP_INDEX_CHANGED')
        OldKraken:Fire('WORKSHOP_INDEX_CHANGED')
        OldKraken:Fire('WORKSHOP_INDEX_CHANGED')
        assert(OldKraken.perfStats['wk.recipes.chg.index'].calls == 3)
        assert(OldKraken.perfStats['wk.recipes.chg.coalesced'].calls == 2)
        assert(#afterQueue == 1)
        afterQueue[1]()
        assert(OldKraken.perfStats['wk.recipes.rnd.changed'].calls == 1)
        OldKraken.WorkshopRecipes:RefreshPanel()
        assert(OldKraken.perfStats['wk.recipes.rnd.refreshPanel'].calls == 1)

        -- WORKSHOP_PROFESSIONS_CHANGED only triggers changed('professions') on masters tab
        afterQueue = {}
        OldKraken.WorkshopRecipes:SelectTab('masters')
        OldKraken.perfStats = {}
        OldKraken:Fire('WORKSHOP_PROFESSIONS_CHANGED')
        assert(OldKraken.perfStats['wk.recipes.chg.professions'].calls == 1)
        assert(#afterQueue == 1)
        afterQueue[1]()

        -- GET_ITEM_INFO_RECEIVED for a pending item triggers changed('itemData')
        afterQueue = {}
        OldKraken.WorkshopRecipes:SelectTab('recipes')
        local itemFrame
        for _, f in ipairs(frames) do
            if f.events and f.events.GET_ITEM_INFO_RECEIVED and f.scripts and f.scripts.OnEvent then itemFrame = f break end
        end
        assert(itemFrame ~= nil)
        local store = OldKraken.DB.workshop.guilds['Realm\\001Guild'].recipes
        store['Alice Mon'] = store['Alice Mon'] or {}
        store['Bob Mon'] = store['Bob Mon'] or {}
        store['Carol Mon'] = store['Carol Mon'] or {}
        OldKraken.WorkshopRecipes:ImportSnapshot('Bob Mon', {{ recipe = 9991, item = 77771, profession = 171, seen = 1700000000, name = 'Uncached', product = '' }})
        OldKraken.WorkshopRecipes:Show(true)
        while #afterQueue > 0 do
            local q = afterQueue; afterQueue = {}
            for _, fn in ipairs(q) do fn() end
        end
        afterQueue = {}
        OldKraken.perfStats = {}
        itemFrame.scripts.OnEvent(itemFrame, 'GET_ITEM_INFO_RECEIVED', 77771, true)
        assert(OldKraken.perfStats['wk.recipes.chg.itemData'] and OldKraken.perfStats['wk.recipes.chg.itemData'].calls == 1)
        assert(#afterQueue == 2) -- changed('itemData') + debounced fireItemDataChanged()
        for _, fn in ipairs(afterQueue) do fn() end

        -- Hidden recipes frame: changed() records reason but does NOT schedule timer or increment coalesced
        local rv = OldKraken.UIHub.pages.workshop.frame.recipesView
        rv:Hide()
        afterQueue = {}
        OldKraken.perfStats = {}
        OldKraken:Fire('WORKSHOP_INDEX_CHANGED')
        assert(OldKraken.perfStats['wk.recipes.chg.index'].calls == 1)
        assert(OldKraken.perfStats['wk.recipes.chg.coalesced'] == nil)
        assert(#afterQueue == 0)
    ''')


def test_workshop_recipes_render_name_cache_and_sort_keys():
    mod = runpy.run_path(str(ROOT / 'tests/test_workshop_orders.py'))
    make_client = mod['client']
    c = make_client('Alice', embedded=True)
    c.execute('''
        local itemCalls, spellCalls = 0, 0
        GetItemInfo = function(id)
            itemCalls = itemCalls + 1
            return 'Item ' .. string.format('%03d', 200 - id), nil, 1, 1, 1, 'Trade Goods', 'Parts', 20, nil, 134400, 0, 7, 0, 0, 0
        end
        GetSpellInfo = function(id)
            spellCalls = spellCalls + 1
            return 'Spell ' .. string.format('%03d', 200 - id), nil, 134400
        end
        C_Item = { GetItemInfo = GetItemInfo }
        C_Spell = nil

        local store = OldKraken.DB.workshop.guilds['Realm\\001Guild'].recipes
        store['Alice Mon'] = store['Alice Mon'] or {}
        store['Bob Mon'] = store['Bob Mon'] or {}
        store['Carol Mon'] = store['Carol Mon'] or {}
        for ownerIdx = 1, 20 do
            local owner = string.format('Crafter%02d Mon', ownerIdx)
            store[owner] = {}
            for rIdx = 1, 15 do
                local recipeID = 5000 + rIdx
                local itemID = (rIdx <= 10) and (8000 + rIdx) or 0
                store[owner][recipeID] = {
                    recipe = recipeID, item = itemID, profession = 171,
                    seen = 1700000000, name = 'Fallback ' .. rIdx, product = '',
                }
            end
        end

        OldKraken.perfEnabled = true
        OldKraken.perfStats = {}
        function OldKraken:PerfRecord(label, elapsedMs, itemCount)
            local s = self.perfStats[label] or { calls = 0, items = 0 }
            s.calls = s.calls + 1
            s.items = s.items + (itemCount or 0)
            self.perfStats[label] = s
        end
        debugprofilestop = function() return 10 end

        OldKraken.WorkshopRecipes:Show()
        -- Flush deferred scanCachedRecords timers
        for _, fn in ipairs(timers) do fn() end

        itemCalls, spellCalls = 0, 0
        OldKraken.perfStats = {}
        OldKraken.WorkshopRecipes:RefreshPanel()
        -- 10 unique items (20 owners each -> 200 records) + 5 unique spells (20 owners each -> 100 records):
        -- all 300 records pass filtering, while byRecipe grouping leaves 15 rows for sorting.
        -- Each unique item/spell must be queried at most once during renderBody().
        assert(itemCalls <= 10, 'GetItemInfo must be called at most once per unique item, got ' .. itemCalls)
        assert(spellCalls <= 5, 'GetSpellInfo must be called at most once per unique spell, got ' .. spellCalls)
        assert(OldKraken.perfStats['wk.recipes.render'].items == itemCalls + spellCalls)
        assert(OldKraken.perfStats['wk.recipes.render.filter'].items == 300, 'filter.items must count all scanned resultSet records, not grouped list')
        assert(OldKraken.perfStats['wk.recipes.render.sort'].items == 15, 'sort.items must count grouped rows')

        -- Verify sort order (name ascending, deterministic across repeat renders)
        local function visibleNames()
            local out = {}
            for _, row in ipairs(frames) do
                if type(row.entry) == 'table' and row.name and row:IsShown() then
                    out[#out + 1] = row.name:GetText() .. '|' .. row.entry.owner
                end
            end
            return out
        end
        local firstOrder = visibleNames()
        assert(#firstOrder == 10, 'page 1 must show 10 sorted rows')
        for i = 2, #firstOrder do
            local prevName = firstOrder[i - 1]:match('^([^|]+)')
            local curName = firstOrder[i]:match('^([^|]+)')
            assert(prevName <= curName, 'rows must be sorted ascending by display name')
        end
        OldKraken.WorkshopRecipes:RefreshPanel()
        local secondOrder = visibleNames()
        for i = 1, #firstOrder do
            assert(firstOrder[i] == secondOrder[i], 'repeat render must keep identical order')
        end

        -- Verify owner tie-break when two distinct recipes resolve to the same display name
        local origSpell = GetSpellInfo
        GetSpellInfo = function(id)
            if id == 5011 or id == 5012 then return 'AAA Tie Spell', nil, 134400 end
            return origSpell(id)
        end
        OldKraken.WorkshopRecipes:ImportSnapshot('Crafter20 Mon', {{ recipe = 5011, item = 0, profession = 171, seen = 1700000001, name = 'T1', product = '' }})
        OldKraken.WorkshopRecipes:ImportSnapshot('Crafter01 Mon', {{ recipe = 5012, item = 0, profession = 171, seen = 1700000001, name = 'T2', product = '' }})
        -- Force non-grouped view via owner filter or check grouped tie-break when only one owner per recipe
        for ownerIdx = 1, 19 do store[string.format('Crafter%02d Mon', ownerIdx)][5011] = nil end
        for ownerIdx = 2, 20 do store[string.format('Crafter%02d Mon', ownerIdx)][5012] = nil end
        OldKraken.WorkshopRecipes:Show(true)
        for _, fn in ipairs(timers) do fn() end
        OldKraken.WorkshopRecipes:RefreshPanel()
        local tieOrder = visibleNames()
        assert(tieOrder[1] == 'AAA Tie Spell|Crafter01 Mon' and tieOrder[2] == 'AAA Tie Spell|Crafter20 Mon',
            'identical display names must tie-break by owner ascending')
        GetSpellInfo = origSpell

        -- Filter path (matchesFilter) also reuses per-render name cache
        local f = OldKraken.UIHub.pages.workshop.frame.recipesView
        f.query:SetText('Spell')
        f.query.scripts.OnTextChanged(f.query, true)
        itemCalls, spellCalls = 0, 0
        OldKraken.WorkshopRecipes:RefreshPanel()
        assert(itemCalls <= 10 and spellCalls <= 5, 'filtered render must also cache name API calls')
    ''')


def test_workshop_recipes_indexes_count_cache_and_masters_perf():
    mod = runpy.run_path(str(ROOT / 'tests/test_workshop_orders.py'))
    make_client = mod['client']
    c = make_client('Alice', embedded=True)
    c.execute('''
        local timers = {}
        C_Timer.After = function(_, fn) timers[#timers + 1] = fn end
        OldKraken.perfEnabled = true
        OldKraken.perfStats = {}
        function OldKraken:PerfRecord(label, elapsedMs, itemCount)
            local s = self.perfStats[label] or { calls = 0, items = 0 }
            s.calls = s.calls + 1
            s.items = s.items + (itemCount or 0)
            self.perfStats[label] = s
        end
        debugprofilestop = function() return 10 end

        local itemInfoCalls = 0
        local bopItems = {}
        local origGetItemInfo = GetItemInfo
        local origCItemGetItemInfo = C_Item and C_Item.GetItemInfo
        local function mockGetItemInfo(id)
            itemInfoCalls = itemInfoCalls + 1
            if id == 88001 then
                return 'Shared Item', nil, 1, 1, 1, 'Trade Goods', 'Parts', 1, '', 134400, 0, 7, 0, bopItems[id] and 1 or 0
            elseif id == 88002 then
                if bopItems[id] == nil then return nil end
                return 'Dynamic BoP Item', nil, 1, 1, 1, 'Armor', 'Cloth', 1, 'INVTYPE_CHEST', 134400, 0, 4, 1, bopItems[id] and 1 or 0
            end
            return origGetItemInfo(id)
        end
        GetItemInfo = mockGetItemInfo
        if C_Item then C_Item.GetItemInfo = mockGetItemInfo end

        local store = OldKraken.DB.workshop.guilds['Realm\\001Guild'].recipes
        store['Alice Mon'] = store['Alice Mon'] or {}
        store['Bob Mon'] = store['Bob Mon'] or {}
        store['Carol Mon'] = store['Carol Mon'] or {}
        -- Same itemID (88001) produced by two professions (164 Blacksmithing, 202 Engineering)
        store['Alice Mon'][1001] = { recipe = 1001, item = 88001, profession = 164, seen = 1700000010, name = 'BS Craft', product = 'Shared Item' }
        store['Bob Mon'][1002] = { recipe = 1002, item = 88001, profession = 202, seen = 1700000020, name = 'Eng Craft', product = 'Shared Item' }
        -- Same recipeID (1001) + different itemID (0) to verify union semantics
        store['Carol Mon'][1001] = { recipe = 1001, item = 0, profession = 164, seen = 1700000030, name = 'BS Craft', product = '' }
        -- Master with an uncached item (88002) for countCachedMasterRecipes itemDataRevision invalidation
        store['Bob Mon'][1003] = { recipe = 1003, item = 88002, profession = 202, seen = 1700000025, name = 'Robes', product = 'Dynamic BoP Item' }

        local profs = OldKraken.DB.workshop.guilds['Realm\\001Guild'].records
        profs['Alice Mon'] = { timestamp = 1700000010, list = { { id = 164, rank = 300, maximum = 300 } } }
        profs['Bob Mon'] = { timestamp = 1700000020, list = { { id = 202, rank = 300, maximum = 300 } } }
        OldKraken:Fire('WORKSHOP_PROFESSIONS_CHANGED')

        -- 1. Cold start (indexedRevision <= 0, C_Timer.After queued, not flushed yet): FindMasters uses synchronous fallback
        local m164 = OldKraken.WorkshopRecipes:FindMasters(88001, 1001, 164)
        assert(#m164 == 2 and m164[1].name == 'Alice Mon' and m164[2].name == 'Carol Mon', 'cold start must still return union for 164')
        local m202 = OldKraken.WorkshopRecipes:FindMasters(88001, 1002, 202)
        assert(#m202 == 1 and m202[1].name == 'Bob Mon', 'cold start must isolate profession 202')
        local mAny = OldKraken.WorkshopRecipes:FindMasters(88001, 0)
        assert(#mAny == 2 and mAny[1].name == 'Alice Mon' and mAny[2].name == 'Bob Mon', 'item-only FindMasters without profession must include both')
        assert(OldKraken.perfStats['wk.recipes.findMasters.fallback'] and OldKraken.perfStats['wk.recipes.findMasters.fallback'].calls == 3,
            'cold start FindMasters must use synchronous fallback before initial index build')

        -- Flush index build -> now indexedRevision == indexRevision
        while #timers > 0 do
            local batch = timers
            timers = {}
            for _, fn in ipairs(batch) do fn() end
        end

        -- 2. Indexed path: exact same results for same itemID across different professions (including recipeID == 0 to force itemProfessionIndex)
        local idx164 = OldKraken.WorkshopRecipes:FindMasters(88001, 1001, 164)
        assert(#idx164 == 2 and idx164[1].name == 'Alice Mon' and idx164[2].name == 'Carol Mon')
        local idx202 = OldKraken.WorkshopRecipes:FindMasters(88001, 1002, 202)
        assert(#idx202 == 1 and idx202[1].name == 'Bob Mon')
        local only164 = OldKraken.WorkshopRecipes:FindMasters(88001, 0, 164)
        assert(#only164 == 1 and only164[1].name == 'Alice Mon', 'itemProfessionIndex must isolate profession 164')
        local only202 = OldKraken.WorkshopRecipes:FindMasters(88001, 0, 202)
        assert(#only202 == 1 and only202[1].name == 'Bob Mon', 'itemProfessionIndex must isolate profession 202')
        local idxAny = OldKraken.WorkshopRecipes:FindMasters(88001, 0)
        assert(#idxAny == 2 and idxAny[1].name == 'Alice Mon' and idxAny[2].name == 'Bob Mon')

        -- 3. Update via ImportSnapshot (adds Dave Mon) while index rebuild is still pending -> reuse previous index without fallback, then update after flush
        local okImport = OldKraken.WorkshopRecipes:ImportSnapshot('Dave Mon', {
            { recipe = 1002, item = 88001, profession = 202, seen = 1700000040, name = 'Eng Craft', product = 'Shared Item' },
        }, true)
        assert(okImport, 'ImportSnapshot must succeed')
        OldKraken.perfStats = {}
        local pending202 = OldKraken.WorkshopRecipes:FindMasters(88001, 0, 202)
        assert(#pending202 == 1 and pending202[1].name == 'Bob Mon', 'must reuse previous index while rebuild is pending')
        assert(OldKraken.perfStats['wk.recipes.findMasters.stale'] and OldKraken.perfStats['wk.recipes.findMasters.stale'].calls == 1)
        assert(OldKraken.perfStats['wk.recipes.findMasters.fallback'] == nil, 'must not run synchronous fallback when indexedRevision > 0')
        while #timers > 0 do local batch = timers; timers = {}; for _, fn in ipairs(batch) do fn() end end
        local rebuilt202 = OldKraken.WorkshopRecipes:FindMasters(88001, 0, 202)
        assert(#rebuilt202 == 2 and rebuilt202[1].name == 'Bob Mon' and rebuilt202[2].name == 'Dave Mon', 'updated itemProfessionIndex must include Dave Mon after rebuild completes')

        -- 4. Tombstone via ImportSnapshot while index rebuild is pending -> reuse previous index without fallback, then flush and verify itemProfessionIndex
        local okDel = OldKraken.WorkshopRecipes:ImportSnapshot('Dave Mon', {
            { recipe = 1002, item = 88001, profession = 202, seen = 1700000045, name = 'Eng Craft', product = 'Shared Item', deleted = true },
        }, false, true)
        assert(okDel)
        OldKraken.perfStats = {}
        local afterForget = OldKraken.WorkshopRecipes:FindMasters(88001, 0, 202)
        assert(#afterForget == 2 and afterForget[1].name == 'Bob Mon' and afterForget[2].name == 'Dave Mon', 'must reuse previous index before tombstone rebuild finishes')
        assert(OldKraken.perfStats['wk.recipes.findMasters.fallback'] == nil, 'must not run synchronous fallback on tombstone when indexedRevision > 0')
        while #timers > 0 do local batch = timers; timers = {}; for _, fn in ipairs(batch) do fn() end end
        local afterFlush = OldKraken.WorkshopRecipes:FindMasters(88001, 0, 202)
        assert(#afterFlush == 1 and afterFlush[1].name == 'Bob Mon')
        while #timers > 0 do local batch = timers; timers = {}; for _, fn in ipairs(batch) do fn() end end
        local final202 = OldKraken.WorkshopRecipes:FindMasters(88001, 0, 202)
        assert(#final202 == 1 and final202[1].name == 'Bob Mon', 'updated itemProfessionIndex must reflect tombstone after rebuild completes')

        -- 5. mastersView sub-metrics and countCachedMasterRecipes cache + invalidation
        OldKraken.WorkshopRecipes:Show()
        while #timers > 0 do local batch = timers; timers = {}; for _, fn in ipairs(batch) do fn() end end
        OldKraken.WorkshopRecipes:SelectTab('masters')
        OldKraken.perfStats = {}
        OldKraken.WorkshopRecipes:RefreshPanel()
        assert(OldKraken.perfStats['wk.recipes.masters.collect'] and OldKraken.perfStats['wk.recipes.masters.collect'].calls == 1)
        assert(OldKraken.perfStats['wk.recipes.masters.counts'] and OldKraken.perfStats['wk.recipes.masters.counts'].calls == 1)
        assert(OldKraken.perfStats['wk.recipes.masters.sort'] and OldKraken.perfStats['wk.recipes.masters.sort'].calls == 1)
        assert(OldKraken.perfStats['wk.recipes.masters.rows'] and OldKraken.perfStats['wk.recipes.masters.rows'].calls == 1)
        assert(OldKraken.perfStats['wk.recipes.masters.detail'] and OldKraken.perfStats['wk.recipes.masters.detail'].calls == 1)

        -- Repeat masters render with unchanged revisions must hit countCachedMasterRecipes cache (0 GetItemInfo calls)
        local rvMasters = OldKraken.UIHub.pages.workshop.frame.recipesView
        local bobRowFound = false
        for _, row in ipairs(frames) do
            if type(row.entry) == 'table' and row.entry.name == 'Bob Mon' and row:IsShown() and row.scripts and row.scripts.OnClick then
                bobRowFound = true
                row.scripts.OnClick(row)
                break
            end
        end
        assert(bobRowFound, 'Bob Mon row must be shown on masters tab')
        assert(rvMasters.detailTitle:GetText():find('Bob Mon', 1, true), 'clicking Bob Mon row must select Bob Mon in detail panel')
        assert(rvMasters.detailInfo:GetText():find('Збережено рецептів: 2', 1, true), 'Bob Mon must initially count 2 recipes before 88002 resolves as BoP')
        itemInfoCalls = 0
        OldKraken.WorkshopRecipes:RefreshPanel()
        assert(itemInfoCalls == 0, 'cached master recipe counts must avoid re-scanning items, got ' .. itemInfoCalls)

        -- Resolve 88002 as BoP and fire GET_ITEM_INFO_RECEIVED -> targeted invalidation clears Bob Mon bucket and updates count to 1
        local itemFrame
        for _, f in ipairs(frames) do
            if f.events and f.events.GET_ITEM_INFO_RECEIVED and f.scripts and f.scripts.OnEvent then itemFrame = f break end
        end
        assert(itemFrame ~= nil)
        bopItems[88002] = true
        itemFrame.scripts.OnEvent(itemFrame, 'GET_ITEM_INFO_RECEIVED', 88002, true)
        itemInfoCalls = 0
        OldKraken.WorkshopRecipes:RefreshPanel()
        assert(itemInfoCalls >= 1, 'targeted item event must invalidate dependent masterRecipeCountCache bucket')
        assert(rvMasters.detailInfo:GetText():find('Збережено рецептів: 1', 1, true),
            'Bob Mon recipe count must drop from 2 to 1 after 88002 resolves as BoP')

        -- 6. selectedType == 'all' short-circuit skips classifyRecipe on recipes tab when bopCache is warm
        OldKraken.WorkshopRecipes:SelectTab('recipes')
        while #timers > 0 do local batch = timers; timers = {}; for _, fn in ipairs(batch) do fn() end end
        local rv = OldKraken.UIHub.pages.workshop.frame.recipesView
        rv.query:SetText('ZZZNoMatch')
        rv.query.scripts.OnTextChanged(rv.query, true)
        while #timers > 0 do local batch = timers; timers = {}; for _, fn in ipairs(batch) do fn() end end
        itemInfoCalls = 0
        OldKraken.WorkshopRecipes:RefreshPanel()
        -- All records are already in bopCache and query matches 0 rows (no recipeIcon calls):
        -- selectedType == 'all' must not call GetItemInfo for classifyRecipe
        assert(itemInfoCalls == 0, 'selectedType == all must skip classifyRecipe GetItemInfo calls, got ' .. itemInfoCalls)

        GetItemInfo = origGetItemInfo
        if C_Item then C_Item.GetItemInfo = origCItemGetItemInfo end
    ''')


def test_workshop_recipes_ui_skips_findmasters_fallback_during_rebuild():
    mod = runpy.run_path(str(ROOT / 'tests/test_workshop_orders.py'))
    make_client = mod['client']
    c = make_client('Alice', embedded=True)
    c.execute('''
        local timers = {}
        C_Timer.After = function(_, fn) timers[#timers + 1] = fn end
        OldKraken.perfEnabled = true
        OldKraken.perfStats = {}
        function OldKraken:PerfRecord(label, elapsedMs, itemCount)
            local s = self.perfStats[label] or { calls = 0, total = 0, items = 0 }
            s.calls = s.calls + 1
            s.total = s.total + (elapsedMs or 0)
            s.items = s.items + (itemCount or 0)
            self.perfStats[label] = s
        end
        debugprofilestop = function() return 10 end

        local store = OldKraken.DB.workshop.guilds['Realm\\001Guild'].recipes
        store['Alice Mon'] = store['Alice Mon'] or {}
        store['Bob Mon'] = store['Bob Mon'] or {}
        store['Alice Mon'][2001] = { recipe = 2001, item = 99001, profession = 164, seen = 1700000010, name = 'BS Sword', product = 'BS Sword' }
        store['Bob Mon'][2001] = { recipe = 2001, item = 99001, profession = 164, seen = 1700000020, name = 'BS Sword', product = 'BS Sword' }

        local function flushTimers()
            while #timers > 0 do
                local batch = timers
                timers = {}
                for _, fn in ipairs(batch) do fn() end
            end
        end

        local function firstVisibleRow()
            for _, row in ipairs(frames) do
                if type(row.entry) == 'table' and row:IsShown() and row.meta then
                    return row
                end
            end
            return nil
        end

        -- 1. Open UI, select row, then trigger rebuild -> UI keeps previous masters without fallback scan
        OldKraken.WorkshopRecipes:Show()
        flushTimers()
        local rv = OldKraken.UIHub.pages.workshop.frame.recipesView
        local row = firstVisibleRow()
        assert(row ~= nil and row.scripts and row.scripts.OnClick)
        row.scripts.OnClick(row)

        OldKraken.WorkshopRecipes:ImportSnapshot('Carol Mon', {
            { recipe = 2002, item = 99002, profession = 164, seen = 1700000030, name = 'BS Axe', product = 'BS Axe' }
        }, false, true)
        OldKraken.perfStats = {}
        OldKraken.WorkshopRecipes:RefreshPanel()
        assert(OldKraken.perfStats['wk.recipes.findMasters.fallback'] == nil, 'UI render during rebuild must not run fallback scan')
        assert(row.meta:GetText():find('2 ', 1, true), 'row must keep previous masters while index rebuilds')
        assert(rv.detailInfo:GetText():find('Майстри: 2', 1, true), 'detail must keep previous masters while index rebuilds')

        -- 2. Direct FindMasters() call while stale (with indexedRevision > 0) reuses previous index without synchronous fallback scan
        OldKraken.perfStats = {}
        local directMasters = OldKraken.WorkshopRecipes:FindMasters(99001, 2001, 164)
        assert(#directMasters == 2)
        assert(OldKraken.perfStats['wk.recipes.findMasters.stale'] and OldKraken.perfStats['wk.recipes.findMasters.stale'].calls == 1)
        assert(OldKraken.perfStats['wk.recipes.findMasters.fallback'] == nil, 'direct FindMasters during rebuild must reuse previous index without fallback')

        -- 3. Flush index rebuild -> WORKSHOP_INDEX_CHANGED triggers changed('index') -> UI updates with real masters
        OldKraken.perfStats = {}
        flushTimers()
        assert(OldKraken.perfStats['wk.recipes.chg.index'] and OldKraken.perfStats['wk.recipes.chg.index'].calls >= 1)
        local function rowForRecipe(recipeId)
            for _, r in ipairs(frames) do
                if type(r.entry) == 'table' and r.entry.record and r.entry.record.recipe == recipeId and r:IsShown() and r.meta then
                    return r
                end
            end
            return nil
        end
        row = rowForRecipe(2001)
        assert(row ~= nil, 'BS Sword row must be visible after index rebuild')
        assert(row.meta:GetText():find('2 ', 1, true), 'row must show 2 masters after index rebuild, got: ' .. tostring(row.meta:GetText()))
        assert(rv.detailInfo:GetText():find('Майстри: 2', 1, true), 'detail must show 2 masters after index rebuild')

        -- Select Bob Mon in detailMasterRows and verify selection survives index rebuild
        local bobDetailRow
        for _, mrow in ipairs(rv.detailMasterRows or {}) do
            if mrow:IsShown() and mrow.masterName == 'Bob Mon' and mrow.scripts and mrow.scripts.OnClick then
                bobDetailRow = mrow
                mrow.scripts.OnClick(mrow)
                break
            end
        end
        assert(bobDetailRow ~= nil, 'Bob Mon must appear in detailMasterRows')
        assert(rv.whisper:IsShown(), 'whisper button must be shown after selecting Bob Mon')

        -- 4. Add & update via ImportSnapshot (Carol Mon): during rebuild UI keeps previous 2 masters without fallback, after flush shows 3 masters and preserves Bob Mon selection
        assert(OldKraken.WorkshopRecipes:ImportSnapshot('Carol Mon', {
            { recipe = 2001, item = 99001, profession = 164, seen = 1700000030, name = 'BS Sword', product = 'BS Sword' },
        }, true))
        OldKraken.perfStats = {}
        OldKraken.WorkshopRecipes:RefreshPanel()
        assert(OldKraken.perfStats['wk.recipes.findMasters.fallback'] == nil, 'UI must not fallback-scan after ImportSnapshot add')
        assert(row.meta:GetText():find('3 ', 1, true), 'row must show masters without updating flicker during rebuild')
        assert(rv.whisper:IsShown(), 'whisper button must stay shown while keeping previous masters')
        flushTimers()
        assert(row.meta:GetText():find('3 ', 1, true), 'row must show 3 masters after add rebuild')
        assert(rv.detailInfo:GetText():find('Майстри: 3', 1, true))
        assert(rv.whisper:IsShown(), 'selectedRecipeMaster (Bob Mon) must be preserved after index rebuild completes')
        assert(bobDetailRow.bg and bobDetailRow.bg:IsShown(), 'Bob Mon detail row highlight must be preserved after rebuild')

        -- Update Carol Mon seen timestamp via ImportSnapshot
        assert(OldKraken.WorkshopRecipes:ImportSnapshot('Carol Mon', {
            { recipe = 2001, item = 99001, profession = 164, seen = 1700000050, name = 'BS Sword', product = 'BS Sword' },
        }, false, true))
        flushTimers()
        assert(rv.detailInfo:GetText():find('Майстри: 3', 1, true))

        -- Select Carol Mon, then tombstone Carol Mon -> selectedRecipeMaster must reset after rebuild completes
        local carolDetailRow
        for _, mrow in ipairs(rv.detailMasterRows or {}) do
            if mrow:IsShown() and mrow.masterName == 'Carol Mon' and mrow.scripts and mrow.scripts.OnClick then
                carolDetailRow = mrow
                mrow.scripts.OnClick(mrow)
                break
            end
        end
        assert(carolDetailRow ~= nil and rv.whisper:IsShown(), 'Carol Mon must be selectable before tombstone')

        -- 5. Tombstone via ImportSnapshot (Carol Mon deleted)
        assert(OldKraken.WorkshopRecipes:ImportSnapshot('Carol Mon', {
            { recipe = 2001, item = 99001, profession = 164, seen = 1700000060, name = 'BS Sword', product = 'BS Sword', deleted = true },
        }, false, true))
        OldKraken.perfStats = {}
        OldKraken.WorkshopRecipes:RefreshPanel()
        assert(OldKraken.perfStats['wk.recipes.findMasters.fallback'] == nil, 'UI must not fallback-scan after tombstone')
        flushTimers()
        assert(row.meta:GetText():find('2 ', 1, true), 'row must drop to 2 masters after tombstone rebuild')
        assert(rv.detailInfo:GetText():find('Майстри: 2', 1, true))
        assert(not rv.whisper:IsShown(), 'selectedRecipeMaster (Carol Mon) must reset after tombstone removes master')

        -- 6. Snapshot import / index reset -> UI must not fallback-scan while index rebuilds, then recovers
        OldKraken.WorkshopRecipes:ImportSnapshot('Carol Mon', {
            { recipe = 2002, item = 99002, profession = 164, seen = 1700000040, name = 'BS Axe', product = 'BS Axe' }
        }, false, true)
        OldKraken.perfStats = {}
        OldKraken.WorkshopRecipes:RefreshPanel()
        assert(OldKraken.perfStats['wk.recipes.findMasters.fallback'] == nil, 'UI must not fallback-scan after scope migration index reset')
        assert(row.meta:GetText():find('2 ', 1, true))
        flushTimers()
        assert(rv.detailInfo:GetText():find('Майстри: 2', 1, true))
    ''')


def test_workshop_get_all_profession_masters_equivalence():
    mod = runpy.run_path(str(ROOT / 'tests/test_workshop_orders.py'))
    make_client = mod['client']
    c = make_client('Alice', embedded=True)
    c.execute('''
        local origAfter = C_Timer.After
        local origGetTime = GetTime
        local baseTime = origGetTime()
        C_Timer.After = function(_, fn) fn() end
        GetTime = function() return baseTime + 60 end
        local scope = OldKraken.DB.workshop.guilds['Realm\\001Guild']
        local recs = scope.records
        -- Direct record with two professions
        recs['Alice Mon'] = {
            timestamp = 1700000100,
            relayed = false,
            list = {
                { id = 164, rank = 300, maximum = 300 },
                { id = 171, rank = 250, maximum = 300 },
            },
        }
        -- Relayed record with 1 profession
        recs['Bob Mon'] = {
            timestamp = 1700000200,
            relayed = true,
            list = {
                { id = 202, rank = 275, maximum = 300 },
            },
        }
        -- Empty record (blocks native fallback via recordBlocksNative)
        recs['Empty Mon'] = { timestamp = 1700000300, list = {} }
        -- Legacy filtered record (allows native fallback via recordBlocksNative)
        recs['Legacy Mon'] = { timestamp = 1700000400, list = {}, legacyFiltered = true }

        -- Native professions: Carol Mon has no record (fallback allowed), Empty Mon & Legacy Mon must be blocked,
        -- Alice Mon must NOT get native=true for 164 (already in records) and must be blocked by her record for 197
        local origClub = C_Club
        C_Club = {
            GetGuildClubId = function() return 1 end,
            GetClubMembers = function() return { 1, 2, 3, 4 } end,
            GetMemberInfo = function(_, id)
                if id == 1 then return { name = 'Carol Mon', profession1ID = 164, profession2ID = 333 }
                elseif id == 2 then return { name = 'Empty Mon', profession1ID = 164 }
                elseif id == 3 then return { name = 'Legacy Mon', profession1ID = 202 }
                elseif id == 4 then return { name = 'Alice Mon', profession1ID = 164, profession2ID = 197 }
                end
            end,
        }
        assert(OldKraken.Workshop:RefreshNativeProfessions(), 'RefreshNativeProfessions must populate nativeProfessions')

        local profIDs = { 164, 171, 182, 186, 197, 202, 333, 393, 755, 773 }
        local profSet = {}
        for _, id in ipairs(profIDs) do profSet[id] = true end

        -- 1. Equivalence: GetAllProfessionMasters(profSet) vs per-id GetProfessionMasters(id)
        local bulk = OldKraken.Workshop:GetAllProfessionMasters(profSet)
        local byProf = {}
        for _, entry in ipairs(bulk) do
            byProf[entry.profession] = byProf[entry.profession] or {}
            byProf[entry.profession][#byProf[entry.profession] + 1] = entry
        end
        for _, id in ipairs(profIDs) do
            local expected = OldKraken.Workshop:GetProfessionMasters(id)
            local actual = byProf[id] or {}
            table.sort(actual, function(a, b) return a.name < b.name end)
            assert(#actual == #expected, 'count mismatch for prof ' .. id .. ': ' .. #actual .. ' vs ' .. #expected)
            for i = 1, #expected do
                local e, a = expected[i], actual[i]
                assert(a.name == e.name and a.profession == id)
                assert(a.rank == e.rank and a.maximum == e.maximum and a.timestamp == e.timestamp)
                assert(a.relayed == e.relayed and a.native == e.native)
            end
        end

        -- Verify blocked vs allowed native fallbacks explicitly
        local foundLegacy = false
        for _, entry in ipairs(bulk) do
            assert(entry.name ~= 'Empty Mon', 'empty record must block native fallback')
            if entry.name == 'Legacy Mon' and entry.profession == 202 and entry.native == true then foundLegacy = true end
            assert(not (entry.name == 'Alice Mon' and entry.profession == 197), 'existing record must block native fallback for Alice Mon')
        end
        assert(foundLegacy, 'legacyFiltered empty record must allow native fallback')

        -- 2. Single-ID filter & default (nil) call
        local single164 = OldKraken.Workshop:GetAllProfessionMasters(164)
        table.sort(single164, function(a, b) return a.name < b.name end)
        local exp164 = OldKraken.Workshop:GetProfessionMasters(164)
        assert(#single164 == #exp164 and single164[1].name == 'Alice Mon' and single164[2].name == 'Carol Mon' and single164[2].native == true)
        local allDefault = OldKraken.Workshop:GetAllProfessionMasters()
        assert(#allDefault == #bulk)

        -- 3. mastersView UI uses GetAllProfessionMasters instead of per-profession GetProfessionMasters,
        --    and preserves filters (online-only, name search) and exact display order
        local singleCalls = 0
        local origSingle = OldKraken.Workshop.GetProfessionMasters
        OldKraken.Workshop.GetProfessionMasters = function(self, id)
            singleCalls = singleCalls + 1
            return origSingle(self, id)
        end
        OldKraken.WorkshopRecipes:Show()
        OldKraken.WorkshopRecipes:SelectTab('masters')
        OldKraken.WorkshopRecipes:RefreshPanel()
        assert(singleCalls == 0, 'mastersView must use bulk GetAllProfessionMasters, got singleCalls=' .. singleCalls)

        local function visibleMasters()
            local out = {}
            for _, row in ipairs(frames) do
                if type(row.entry) == 'table' and row:IsShown() and row.meta then
                    out[#out + 1] = row.entry.name .. ':' .. tostring(row.entry.profession)
                end
            end
            return out
        end
        local orderBulk = visibleMasters()
        local expectedOrder = { 'Alice Mon:171', 'Alice Mon:164', 'Bob Mon:202', 'Carol Mon:333', 'Carol Mon:164', 'Legacy Mon:202' }
        assert(#orderBulk == #expectedOrder, 'must show 6 master-profession rows')
        for i = 1, #expectedOrder do
            assert(orderBulk[i] == expectedOrder[i], 'row ' .. i .. ' expected ' .. expectedOrder[i] .. ', got ' .. tostring(orderBulk[i]))
        end

        -- Name filter
        local rv = OldKraken.UIHub.pages.workshop.frame.recipesView
        rv.query:SetText('bob')
        rv.query.scripts.OnTextChanged(rv.query, true)
        OldKraken.WorkshopRecipes:RefreshPanel()
        local filteredBob = visibleMasters()
        assert(#filteredBob == 1 and filteredBob[1] == 'Bob Mon:202')

        -- Online-only filter
        rv.query:SetText('')
        rv.query.scripts.OnTextChanged(rv.query, true)
        rv.onlineOnly.scripts.OnClick(rv.onlineOnly)
        local onlineOnlyRows = visibleMasters()
        assert(#onlineOnlyRows == 2 and onlineOnlyRows[1]:find('^Alice Mon:') and onlineOnlyRows[2]:find('^Alice Mon:'))

        OldKraken.Workshop.GetProfessionMasters = origSingle
        C_Club = origClub
        C_Timer.After = origAfter
        GetTime = origGetTime
    ''')


def test_workshop_recipes_render_filter_short_circuit():
    mod = runpy.run_path(str(ROOT / 'tests/test_workshop_orders.py'))
    make_client = mod['client']
    c = make_client('Alice', embedded=True)
    c.execute('''
        local itemReady = false
        local callsById = {}
        GetItemInfo = function(id)
            callsById[id] = (callsById[id] or 0) + 1
            if not itemReady then return nil end
            if id == 91002 then
                return 'BoP Sword', nil, 4, 1, 1, 'Weapon', 'Sword', 1, 'INVTYPE_WEAPON', 135349, 0, 2, 0, 1, 0
            end
            return 'Item ' .. tostring(id), nil, 2, 1, 1, 'Trade Goods', 'Parts', 20, nil, 134400, 0, 7, 0, 0, 0
        end
        C_Item = { GetItemInfo = GetItemInfo }
        C_Spell = nil

        -- Alice Mon is online (player); Bob Mon is online; Carol Mon is offline
        GetNumGuildMembers = function() return 3 end
        GetGuildRosterInfo = function(i)
            if i == 1 then return 'Alice Mon', 'Officer', 1, 60, 'Mage', '', '', '', true, 0, 'MAGE'
            elseif i == 2 then return 'Bob Mon', 'Member', 2, 60, 'Warrior', '', '', '', true, 0, 'WARRIOR'
            elseif i == 3 then return 'Carol Mon', 'Member', 2, 60, 'Priest', '', '', '', false, 0, 'PRIEST'
            end
        end

        local store = OldKraken.DB.workshop.guilds['Realm\\001Guild'].recipes
        store['Bob Mon'] = {
            [9101] = { recipe = 9101, item = 91001, profession = 171, seen = 1700000100, name = 'Online Elixir', product = 'Online Elixir' },
            [9102] = { recipe = 9102, item = 91002, profession = 171, seen = 1700000100, name = 'BoP Blade', product = 'BoP Blade' },
        }
        store['Carol Mon'] = {
            [9103] = { recipe = 9103, item = 91003, profession = 171, seen = 1700000200, name = 'Offline Flask', product = 'Offline Flask' },
            [9104] = { recipe = 9104, item = 91004, profession = 202, seen = 1700000200, name = 'Offline Gadget', product = 'Offline Gadget' },
        }

        OldKraken.WorkshopRecipes:Show()
        while #timers > 0 do local batch = timers; timers = {}; for _, fn in ipairs(batch) do fn() end end

        local rv = OldKraken.UIHub.pages.workshop.frame.recipesView
        local function visibleRecipes()
            local out = {}
            for _, row in ipairs(frames) do
                if type(row.entry) == 'table' and row:IsShown() and row.entry.record then
                    out[row.entry.record.recipe] = row.entry.owner
                end
            end
            return out
        end

        -- Now enable item metadata and reset call counters; availableTypeCache is already populated for this context
        itemReady = true
        callsById = {}

        -- 1. mastersOnline = true must short-circuit offline Carol Mon before isBindOnPickup/GetItemInfo
        rv.onlineOnly.scripts.OnClick(rv.onlineOnly)
        assert((callsById[91003] or 0) == 0, 'offline owner item 91003 must not be queried when mastersOnline=true, got ' .. tostring(callsById[91003]))
        assert((callsById[91004] or 0) == 0, 'offline owner item 91004 must not be queried when mastersOnline=true, got ' .. tostring(callsById[91004]))
        local visOnline = visibleRecipes()
        assert(visOnline[9101] == 'Bob Mon', 'online recipe 9101 must be shown')
        assert(visOnline[9102] == nil, 'BoP recipe 9102 must be filtered out')
        assert(visOnline[9103] == nil and visOnline[9104] == nil, 'offline recipes must be filtered out')

        -- 2. Turn mastersOnline back off and filter by recipe:9104 -> must not query 91001/91003
        rv.onlineOnly.scripts.OnClick(rv.onlineOnly)
        callsById = {}
        rv.query:SetText('recipe:9104')
        rv.query.scripts.OnTextChanged(rv.query, true)
        OldKraken.WorkshopRecipes:RefreshPanel()
        assert((callsById[91001] or 0) == 0, 'non-matching recipe 9101 item must not be queried under recipe:9104 filter')
        assert((callsById[91003] or 0) == 0, 'non-matching recipe 9103 item must not be queried under recipe:9104 filter')
        local visRecipe = visibleRecipes()
        assert(visRecipe[9104] == 'Carol Mon' and visRecipe[9101] == nil, 'recipe:9104 filter must show only recipe 9104')

        -- 3. item:91003 filter and text search filter still match accurately
        rv.query:SetText('item:91003')
        rv.query.scripts.OnTextChanged(rv.query, true)
        OldKraken.WorkshopRecipes:RefreshPanel()
        local visItem = visibleRecipes()
        assert(visItem[9103] == 'Carol Mon' and visItem[9104] == nil, 'item:91003 filter must show only recipe 9103')

        rv.query:SetText('elixir')
        rv.query.scripts.OnTextChanged(rv.query, true)
        OldKraken.WorkshopRecipes:RefreshPanel()
        local visText = visibleRecipes()
        assert(visText[9101] == 'Bob Mon' and visText[9103] == nil, 'text filter must match Online Elixir')
    ''')


def test_workshop_recipes_masters_counts_diagnostics():
    mod = runpy.run_path(str(ROOT / 'tests/test_workshop_orders.py'))
    make_client = mod['client']

    def setup_fixture(c):
        c.execute('''
            GetItemInfo = function(id)
                if id == 92001 then
                    return 'Known Normal', nil, 1, 1, 1, 'Trade Goods', 'Parts', 20, nil, 134400, 0, 7, 0, 0, 0
                elseif id == 92002 then
                    return 'Known BoP', nil, 4, 1, 1, 'Weapon', 'Sword', 1, 'INVTYPE_WEAPON', 135349, 0, 2, 0, 1, 0
                end
                return nil
            end
            C_Item = { GetItemInfo = GetItemInfo, RequestLoadItemDataByID = function() end }
            C_Spell = nil
            debugprofilestop = function() return 10 end
            OldKraken.perfStats = {}
            function OldKraken:PerfRecord(label, elapsedMs, itemCount)
                local s = self.perfStats[label] or { calls = 0, items = 0 }
                s.calls = s.calls + 1
                s.items = s.items + (itemCount or 0)
                self.perfStats[label] = s
            end

            GetNumGuildMembers = function() return 3 end
            GetGuildRosterInfo = function(i)
                if i == 1 then return 'Alice Mon', 'Officer', 1, 60, 'Mage', '', '', '', true, 0, 'MAGE'
                elseif i == 2 then return 'Bob Mon', 'Member', 2, 60, 'Warrior', '', '', '', true, 0, 'WARRIOR'
                elseif i == 3 then return 'Carol Mon', 'Member', 2, 60, 'Priest', '', '', '', true, 0, 'PRIEST'
                end
            end

            local store = OldKraken.DB.workshop.guilds['Realm\\001Guild'].recipes
            store['Alice Mon'] = {
                [9201] = { recipe = 9201, item = 92001, profession = 164, seen = 1700000100, name = 'Valid Non-BoP', product = 'Known Normal' },
                [9202] = { recipe = 9202, item = 92002, profession = 164, seen = 1700000100, name = 'Valid BoP', product = 'Known BoP' },
                [9203] = { recipe = 9203, item = 92003, profession = 202, seen = 1700000100, name = 'Other Prof', product = '' },
                [9204] = { recipe = 0, item = 92001, profession = 164, seen = 1700000100, name = 'Invalid Recipe', product = 'Known Normal' },
            }
            store['Bob Mon'] = {
                [9211] = { recipe = 9211, item = 92003, profession = 202, seen = 1700000100, name = 'Unknown A1', product = '' },
                [9212] = { recipe = 9212, item = 92003, profession = 202, seen = 1700000100, name = 'Unknown A2', product = '' },
                [9213] = { recipe = 9213, item = 92004, profession = 202, seen = 1700000100, name = 'Unknown B1', product = '' },
            }
            store['Carol Mon'] = nil

            local profs = OldKraken.DB.workshop.guilds['Realm\\001Guild'].records
            profs['Alice Mon'] = { timestamp = 1700000100, list = { { id = 164, rank = 300, maximum = 300 } } }
            profs['Bob Mon'] = { timestamp = 1700000100, list = { { id = 202, rank = 300, maximum = 300 } } }
            profs['Carol Mon'] = { timestamp = 1700000100, list = { { id = 171, rank = 300, maximum = 300 } } }
            OldKraken:Fire('WORKSHOP_PROFESSIONS_CHANGED')
        ''')

    # 1. Perf off: no perfStats entries created, functional counts unchanged
    c_off = make_client('Alice', embedded=True)
    setup_fixture(c_off)
    c_off.execute('''
        OldKraken.perfEnabled = false
        OldKraken.perfStats = {}
        OldKraken.WorkshopRecipes:Show()
        while #timers > 0 do local batch = timers; timers = {}; for _, fn in ipairs(batch) do fn() end end
        OldKraken.WorkshopRecipes:SelectTab('masters')
        OldKraken.WorkshopRecipes:RefreshPanel()

        assert(OldKraken.perfStats['wk.recipes.masters.counts'] == nil)
        assert(OldKraken.perfStats['wk.recipes.masters.counts.bucketCacheMiss'] == nil)
        assert(OldKraken.perfStats['wk.recipes.masters.counts.scanned'] == nil)
        assert(OldKraken.perfStats['wk.recipes.masters.counts.unknownItemData'] == nil)

        local rv = OldKraken.UIHub.pages.workshop.frame.recipesView
        local function clickMaster(name)
            for _, row in ipairs(frames) do
                if type(row.entry) == 'table' and row.entry.name == name and row:IsShown() and row.scripts and row.scripts.OnClick then
                    row.scripts.OnClick(row)
                    return true
                end
            end
            return false
        end
        assert(clickMaster('Alice Mon') and rv.detailInfo:GetText():find('Збережено рецептів: 1', 1, true))
        assert(clickMaster('Bob Mon') and rv.detailInfo:GetText():find('Збережено рецептів: 3', 1, true))
        assert(clickMaster('Carol Mon') and rv.detailInfo:GetText():find('Рецепти ще не синхронізовані', 1, true))
    ''')

    # 2. Perf on: cold pass counts, warm-cache re-render, and detail-panel isolation
    c_on = make_client('Alice', embedded=True)
    setup_fixture(c_on)
    c_on.execute('''
        local timers = {}
        C_Timer.After = function(_, fn) timers[#timers + 1] = fn end
        OldKraken.perfEnabled = true
        OldKraken.perfStats = {}
        OldKraken.WorkshopRecipes:Show()
        OldKraken.perfStats = {}
        OldKraken.WorkshopRecipes:SelectTab('masters')
        assert(OldKraken.perfStats['wk.recipes.masters.counts'] and OldKraken.perfStats['wk.recipes.masters.counts'].calls == 1)
        local miss = OldKraken.perfStats['wk.recipes.masters.counts.bucketCacheMiss']
        local scanned = OldKraken.perfStats['wk.recipes.masters.counts.scanned']
        local unknown = OldKraken.perfStats['wk.recipes.masters.counts.unknownItemData']
        assert(miss and miss.calls == 1 and miss.items == 2, 'expected 2 bucket cache misses (Carol missing bucket excluded), got ' .. tostring(miss and miss.items))
        assert(scanned and scanned.calls == 1 and scanned.items == 7, 'expected 7 raw scanned records (4 Alice + 3 Bob), got ' .. tostring(scanned and scanned.items))
        assert(unknown and unknown.calls == 1 and unknown.items == 4, 'expected 4 unknownItemData calls (Alice 9203 + Bob 9211/9212/9213 after single-pass per-master cache), got ' .. tostring(unknown and unknown.items))
        while #timers > 0 do local batch = timers; timers = {}; for _, fn in ipairs(batch) do fn() end end

        -- Warm-cache re-render (toggle onlineOnly to miss mastersCache while masterRecipeCountCache stays warm)
        local rv = OldKraken.UIHub.pages.workshop.frame.recipesView
        OldKraken.perfStats = {}
        rv.onlineOnly.scripts.OnClick(rv.onlineOnly)
        assert(OldKraken.perfStats['wk.recipes.masters.counts'] and OldKraken.perfStats['wk.recipes.masters.counts'].calls == 1)
        assert(OldKraken.perfStats['wk.recipes.masters.counts.bucketCacheMiss'].items == 0, 'warm-cache re-render must record 0 bucketCacheMiss')
        assert(OldKraken.perfStats['wk.recipes.masters.counts.scanned'].items == 0, 'warm-cache re-render must record 0 scanned')
        assert(OldKraken.perfStats['wk.recipes.masters.counts.unknownItemData'].items == 0, 'warm-cache re-render must record 0 unknownItemData')

        -- Detail-panel and recipes-tab calls must not pollute masters.counts counters
        OldKraken.perfStats = {}
        for _, row in ipairs(frames) do
            if type(row.entry) == 'table' and row.entry.name == 'Bob Mon' and row:IsShown() and row.scripts and row.scripts.OnClick then
                row.scripts.OnClick(row)
                break
            end
        end
        OldKraken.WorkshopRecipes:SelectTab('recipes')
        while #timers > 0 do local batch = timers; timers = {}; for _, fn in ipairs(batch) do fn() end end
        assert(OldKraken.perfStats['wk.recipes.masters.counts.bucketCacheMiss'] == nil)
        assert(OldKraken.perfStats['wk.recipes.masters.counts.scanned'] == nil)
        assert(OldKraken.perfStats['wk.recipes.masters.counts.unknownItemData'] == nil)
    ''')


def test_workshop_recipes_targeted_count_invalidation():
    mod = runpy.run_path(str(ROOT / 'tests/test_workshop_orders.py'))
    make_client = mod['client']
    c = make_client('Alice', embedded=True)
    c.execute('''
        local itemMeta = {
            [93001] = { name = 'Known A', bindType = 0 },
            [93002] = { name = 'Known B', bindType = 0 },
        }
        GetItemInfo = function(id)
            local m = itemMeta[id]
            if not m then return nil end
            return m.name, nil, 1, 1, 1, 'Trade Goods', 'Parts', 20, nil, 134400, 0, 7, 0, m.bindType, 0
        end
        C_Item = { GetItemInfo = GetItemInfo, RequestLoadItemDataByID = function() end }
        C_Spell = nil
        debugprofilestop = function() return 10 end
        OldKraken.perfEnabled = true
        OldKraken.perfStats = {}
        function OldKraken:PerfRecord(label, elapsedMs, itemCount)
            local s = self.perfStats[label] or { calls = 0, items = 0 }
            s.calls = s.calls + 1
            s.items = s.items + (itemCount or 0)
            self.perfStats[label] = s
        end

        GetNumGuildMembers = function() return 3 end
        GetGuildRosterInfo = function(i)
            if i == 1 then return 'Alice Mon', 'Officer', 1, 60, 'Mage', '', '', '', true, 0, 'MAGE'
            elseif i == 2 then return 'Bob Mon', 'Member', 2, 60, 'Warrior', '', '', '', true, 0, 'WARRIOR'
            elseif i == 3 then return 'Carol Mon', 'Member', 2, 60, 'Priest', '', '', '', true, 0, 'PRIEST'
            end
        end

        local store = OldKraken.DB.workshop.guilds['Realm\\001Guild'].recipes
        store['Alice Mon'] = {
            [9311] = { recipe = 9311, item = 93001, profession = 164, seen = 1700000100, name = 'Alice A', product = 'Known A' },
            [9312] = { recipe = 9312, item = 93002, profession = 164, seen = 1700000100, name = 'Alice B', product = 'Known B' },
        }
        store['Bob Mon'] = {
            [9321] = { recipe = 9321, item = 93001, profession = 202, seen = 1700000100, name = 'Bob Known', product = 'Known A' },
            [9322] = { recipe = 9322, item = 93003, profession = 202, seen = 1700000100, name = 'Bob Unk BoP', product = '' },
            [9323] = { recipe = 9323, item = 93004, profession = 202, seen = 1700000100, name = 'Bob Unk NonBoP', product = '' },
        }
        store['Carol Mon'] = {
            [9331] = { recipe = 9331, item = 93001, profession = 171, seen = 1700000100, name = 'Carol Known', product = 'Known A' },
            [9332] = { recipe = 9332, item = 93005, profession = 171, seen = 1700000100, name = 'Carol Unk', product = '' },
        }

        local profs = OldKraken.DB.workshop.guilds['Realm\\001Guild'].records
        profs['Alice Mon'] = { timestamp = 1700000100, list = { { id = 164, rank = 300, maximum = 300 } } }
        profs['Bob Mon'] = { timestamp = 1700000100, list = { { id = 202, rank = 300, maximum = 300 } } }
        profs['Carol Mon'] = { timestamp = 1700000100, list = { { id = 171, rank = 300, maximum = 300 } } }
        OldKraken:Fire('WORKSHOP_PROFESSIONS_CHANGED')

        local itemFrame
        for _, f in ipairs(frames) do
            if f.events and f.events.GET_ITEM_INFO_RECEIVED and f.scripts and f.scripts.OnEvent then
                itemFrame = f
                break
            end
        end
        assert(itemFrame ~= nil, 'itemEvents frame must exist')

        local function clickMaster(name)
            for _, row in ipairs(frames) do
                if type(row.entry) == 'table' and row.entry.name == name and row:IsShown() and row.scripts and row.scripts.OnClick then
                    row.scripts.OnClick(row)
                    return true
                end
            end
            return false
        end

        -- 1. Cold pass populates all 3 buckets and registers unknownBucketsByItem for 93003, 93004, 93005
        local deferredTimers = {}
        local origAfter = C_Timer.After
        C_Timer.After = function(_, fn) deferredTimers[#deferredTimers + 1] = fn end
        OldKraken.WorkshopRecipes:Show()
        local rv = OldKraken.UIHub.pages.workshop.frame.recipesView
        OldKraken.perfStats = {}
        OldKraken.WorkshopRecipes:SelectTab('masters')
        assert(OldKraken.perfStats['wk.recipes.masters.counts.bucketCacheMiss'].items == 3)
        C_Timer.After = origAfter
        while #deferredTimers > 0 do local batch = deferredTimers; deferredTimers = {}; for _, fn in ipairs(batch) do fn() end end
        assert(clickMaster('Alice Mon') and rv.detailInfo:GetText():find('Збережено рецептів: 2', 1, true))
        assert(clickMaster('Bob Mon') and rv.detailInfo:GetText():find('Збережено рецептів: 3', 1, true))
        assert(clickMaster('Carol Mon') and rv.detailInfo:GetText():find('Збережено рецептів: 2', 1, true))

        -- 2. Item event for ID with no recorded dependent buckets must not reset any warm bucket
        OldKraken.WorkshopRecipes:ItemName(93099) -- sets pendingItems[93099] = true without bucket dependency
        itemMeta[93099] = { name = 'Unrelated Item', bindType = 0 }
        OldKraken.perfStats = {}
        itemFrame.scripts.OnEvent(itemFrame, 'GET_ITEM_INFO_RECEIVED', 93099, true)
        assert(OldKraken.perfStats['wk.recipes.masters.counts'] == nil, 'item event must not trigger immediate recount or mastersCache invalidation')
        OldKraken.WorkshopRecipes:RefreshPanel()
        assert(OldKraken.perfStats['wk.recipes.masters.counts.bucketCacheMiss'].items == 0, 'unrelated item event must not invalidate any warm bucket')
        assert(OldKraken.perfStats['wk.recipes.masters.counts.scanned'].items == 0)

        -- 3. unknown -> known BoP: invalidates only Bob Mon bucket, count drops from 3 to 2; Alice & Carol remain warm
        itemMeta[93003] = { name = 'Bob BoP Item', bindType = 1 }
        OldKraken.perfStats = {}
        itemFrame.scripts.OnEvent(itemFrame, 'GET_ITEM_INFO_RECEIVED', 93003, true)
        assert(OldKraken.perfStats['wk.recipes.masters.counts'] == nil, 'item event must not invalidate mastersCache')
        OldKraken.WorkshopRecipes:RefreshPanel()
        assert(OldKraken.perfStats['wk.recipes.masters.counts.bucketCacheMiss'].items == 1, 'only Bob Mon bucket must miss after 93003 resolves')
        assert(OldKraken.perfStats['wk.recipes.masters.counts.scanned'].items == 3, 'only Bob Mon 3 records must be scanned')
        assert(clickMaster('Bob Mon') and rv.detailInfo:GetText():find('Збережено рецептів: 2', 1, true), 'Bob Mon count must drop to 2 after 93003 resolves as BoP')
        assert(clickMaster('Alice Mon') and rv.detailInfo:GetText():find('Збережено рецептів: 2', 1, true))
        assert(clickMaster('Carol Mon') and rv.detailInfo:GetText():find('Збережено рецептів: 2', 1, true))

        -- 4. unknown -> known non-BoP: invalidates only Bob Mon once, count remains 2, subsequent render stays cached
        itemMeta[93004] = { name = 'Bob NonBoP Item', bindType = 0 }
        itemFrame.scripts.OnEvent(itemFrame, 'GET_ITEM_INFO_RECEIVED', 93004, true)
        OldKraken.perfStats = {}
        OldKraken.WorkshopRecipes:RefreshPanel()
        assert(OldKraken.perfStats['wk.recipes.masters.counts.bucketCacheMiss'].items == 1, 'only Bob Mon bucket must miss after 93004 resolves')
        assert(OldKraken.perfStats['wk.recipes.masters.counts.scanned'].items == 3)
        assert(OldKraken.perfStats['wk.recipes.masters.counts.unknownItemData'].items == 0)
        assert(clickMaster('Bob Mon') and rv.detailInfo:GetText():find('Збережено рецептів: 2', 1, true))

        OldKraken.perfStats = {}
        OldKraken.WorkshopRecipes:RefreshPanel()
        assert(OldKraken.perfStats['wk.recipes.masters.counts.bucketCacheMiss'].items == 0, 'subsequent render must hit warm cache')
        assert(OldKraken.perfStats['wk.recipes.masters.counts.scanned'].items == 0)

        -- 5. indexRevision change clears both count cache and unknownBucketsByItem
        OldKraken.perfStats = {}
        local okDel = OldKraken.WorkshopRecipes:ImportSnapshot('Carol Mon', {
            { recipe = 9332, item = 93005, profession = 171, seen = 1700000200, name = 'Carol Unk', product = '', deleted = true },
        }, false, true)
        assert(okDel, 'tombstone ImportSnapshot must succeed')
        while #timers > 0 do local batch = timers; timers = {}; for _, fn in ipairs(batch) do fn() end end
        assert(OldKraken.perfStats['wk.recipes.masters.counts.bucketCacheMiss'].items == 3, 'indexRevision change must clear all count buckets')
        assert(clickMaster('Carol Mon') and rv.detailInfo:GetText():find('Збережено рецептів: 1', 1, true))

        itemMeta[93005] = { name = 'Carol Old Unk', bindType = 1 }
        itemFrame.scripts.OnEvent(itemFrame, 'GET_ITEM_INFO_RECEIVED', 93005, true)
        OldKraken.perfStats = {}
        OldKraken.WorkshopRecipes:RefreshPanel()
        assert(OldKraken.perfStats['wk.recipes.masters.counts.bucketCacheMiss'].items == 0, 'stale unknownBucketsByItem from previous indexRevision must be cleared')
    ''')


def test_workshop_recipes_profession_index_fast_path_and_guards():
    mod = runpy.run_path(str(ROOT / 'tests/test_workshop_orders.py'))
    make_client = mod['client']
    c = make_client('Alice', embedded=True)
    c.execute('''
        local timers = {}
        C_Timer.After = function(_, fn) timers[#timers + 1] = fn end
        local items = {
            [88001] = {'Alch Potion', 'Consumable', 'Potion', '', 0, 1, 0},
            [88002] = {'BS Plate', 'Armor', 'Plate', 'INVTYPE_CHEST', 4, 4, 0},
            [88003] = {'BS Weapon', 'Weapon', 'Sword', 'INVTYPE_WEAPON', 2, 7, 0},
        }
        GetItemInfo = nil
        C_Item = C_Item or {}
        C_Item.GetItemInfo = function(id)
            local d = items[id]
            if not d then return nil end
            return d[1], nil, 1, 1, 1, d[2], d[3], 1, d[4], 134400, 0, d[5], d[6], d[7]
        end

        local function flushTimers()
            local guard = 0
            while #timers > 0 do
                guard = guard + 1; assert(guard < 5000)
                local batch = timers; timers = {}
                for _, fn in ipairs(batch) do fn() end
            end
        end

        local scope = OldKraken.DB.workshop.guilds['Realm\\001Guild']
        -- Seed 5200 Alchemy recipes (above 5000 limit) and 300 Blacksmithing recipes
        for i = 1, 26 do
            local owner = string.format('Alch%02d Mon', i)
            local t = {}
            for r = 1, 200 do
                local id = 10000 + i * 250 + r
                t[id] = { recipe = id, item = 88001, profession = 171, seen = 1700000000, name = 'Potion ' .. id, product = 'Alch Potion' }
            end
            scope.recipes[owner] = t
        end
        scope.recipes['Dual Mon'] = {
            [20001] = { recipe = 20001, item = 88001, profession = 171, seen = 1700000000, name = 'Dual Potion', product = 'Alch Potion' },
            [20002] = { recipe = 20002, item = 88002, profession = 164, seen = 1700000000, name = 'Dual Plate', product = 'BS Plate' },
        }
        scope.recipes['Smith Mon'] = {
            [20003] = { recipe = 20003, item = 88003, profession = 164, seen = 1700000000, name = 'Smith Sword', product = 'BS Weapon' },
        }

        _G.OldKrakenRecipeTypeFilterButton = CreateFrame('Button')
        debugprofilestop = function() return 10 end
        OldKraken.perfEnabled = true
        OldKraken.perfStats = {}
        function OldKraken:PerfRecord(label, elapsedMs, itemCount)
            local s = self.perfStats[label] or { calls = 0, total = 0, items = 0 }
            s.calls = s.calls + 1
            s.total = s.total + (elapsedMs or 0)
            s.items = s.items + (itemCount or 0)
            self.perfStats[label] = s
        end

        -- 1. Cold open builds index, then fast-path prof:<id> and '' use professionIndex with zero scanCachedRecords
        OldKraken.WorkshopRecipes:Show()
        flushTimers()
        local rv = OldKraken.UIHub.pages.workshop.frame.recipesView

        OldKraken.perfStats = {}
        OldKraken.WorkshopRecipes:ShowProfession(171)
        assert(OldKraken.perfStats['wk.recipes.scan'] == nil, 'prof:<id> fast-path must not run scanCachedRecords')
        local countText = rv.count:GetText()
        local shownCount = tonumber(countText:match('Знайдено:%s*(%d+)'))
        assert(shownCount == 5000, 'prof:171 fast-path must respect limit=5000, got ' .. tostring(shownCount))

        -- Profession typeFilter uses professionIndex synchronously without scanCachedRecords
        local dd = OldKrakenRecipeTypeFilter
        choices = {}
        dd.dropdown(dd, 1)
        local hasPotion, hasArmor = false, false
        for _, o in ipairs(choices) do
            if o.value == 'potion' then hasPotion = true end
            if o.value == 'armor' then hasArmor = true end
        end
        assert(hasPotion and not hasArmor, 'profession typeFilter must show only potion for Alchemy')
        assert(OldKraken.perfStats['wk.recipes.scan'] == nil, 'profession-only typeFilter must not run scanCachedRecords')

        -- SelectTab('masters') -> SelectTab('recipes') without redundant scans
        OldKraken.WorkshopRecipes:SelectTab('masters')
        assert(OldKraken.perfStats['wk.recipes.scan'] == nil, 'SelectTab(masters) must not run scanCachedRecords')
        OldKraken.WorkshopRecipes:SelectTab('recipes')
        assert(OldKraken.perfStats['wk.recipes.scan'] == nil, 'SelectTab(recipes) must use professionIndex fast-path')

        -- 2. Picker mode (Choose) + filter uses fast-path and respects SupportsProfession
        OldKraken.Workshop:Show('orders')
        local picked = nil
        OldKraken.WorkshopRecipes:Choose(function(r) picked = r end, 164)
        assert(OldKraken.perfStats['wk.recipes.scan'] == nil, 'Choose() must use professionIndex fast-path')
        assert(rv.count:GetText():find('Знайдено: 2 ', 1, true), 'Choose(164) must show 2 Blacksmithing recipes')
        rv.query:SetText('Sword')
        rv.query.scripts.OnTextChanged(rv.query)
        assert(OldKraken.perfStats['wk.recipes.scan'] == nil, 'Choose() text filter must use professionIndex fast-path')
        assert(rv.count:GetText():find('Знайдено: 1 ', 1, true), 'Choose(164) filtered by Sword must show 1 recipe')
        OldKraken.Workshop:Back()

        -- 3. viewOwner + professionContext intersection in ensureAvailableTypes()
        OldKraken.WorkshopRecipes:ShowMemberProfession('Dual Mon', 164)
        flushTimers()
        choices = {}
        dd.dropdown(dd, 1)
        local dualHasArmor, dualHasPotion = false, false
        for _, o in ipairs(choices) do
            if o.value == 'armor' then dualHasArmor = true end
            if o.value == 'potion' then dualHasPotion = true end
        end
        assert(dualHasArmor and not dualHasPotion, 'viewOwner + professionContext must intersect to Blacksmithing only')

        -- 4. Stale resultSet refresh on WORKSHOP_INDEX_CHANGED + deferred rebuild when hidden / on masters
        OldKraken.WorkshopRecipes:ShowProfession(164)
        flushTimers()
        assert(rv.count:GetText():find('Знайдено: 2 ', 1, true))
        assert(OldKraken.WorkshopRecipes:ImportSnapshot('Smith Mon', {
            { recipe = 20004, item = 88002, profession = 164, seen = 1700000010, name = 'Smith Plate 2', product = 'BS Plate' }
        }, false, true))
        flushTimers()
        assert(rv.count:GetText():find('Знайдено: 3 ', 1, true), 'visible recipes view must auto-refresh resultSet after WORKSHOP_INDEX_CHANGED')

        -- Defer while on masters tab, then rebuild when switching back
        OldKraken.WorkshopRecipes:SelectTab('masters')
        assert(OldKraken.WorkshopRecipes:ImportSnapshot('Smith Mon', {
            { recipe = 20005, item = 88002, profession = 164, seen = 1700000020, name = 'Smith Plate 3', product = 'BS Plate' }
        }, false, true))
        flushTimers()
        OldKraken.WorkshopRecipes:SelectTab('recipes')
        flushTimers()
        assert(rv.count:GetText():find('Знайдено: 4 ', 1, true), 'returning from masters tab must rebuild deferred dirty resultSet')

        -- Defer while hidden, then rebuild when shown
        rv:Hide()
        assert(OldKraken.WorkshopRecipes:ImportSnapshot('Smith Mon', {
            { recipe = 20006, item = 88002, profession = 164, seen = 1700000030, name = 'Smith Plate 4', product = 'BS Plate' }
        }, false, true))
        flushTimers()
        OldKraken.WorkshopRecipes:Show()
        flushTimers()
        assert(rv.count:GetText():find('Знайдено: 5 ', 1, true), 'showing hidden view must rebuild deferred dirty resultSet')

        -- 5. indexRevision bump during active scan triggers retry, and typeFilter waits without parallel global scan
        assert(OldKraken.WorkshopRecipes:ImportSnapshot('Smith Mon', {
            { recipe = 20007, item = 88002, profession = 164, seen = 1700000040, name = 'Smith Plate 5', product = 'BS Plate' }
        }, false, true))
        -- Start index scan via RefreshPanel() without flushing
        OldKraken.WorkshopRecipes:RefreshPanel()
        -- While index scan is in-flight after background ImportSnapshot (indexedRevision > 0),
        -- typeFilter preserves existing types for same contextKey without spawning parallel global typeScan
        OldKraken.perfStats = {}
        choices = {}
        dd.dropdown(dd, 1)
        local sawLoading = false
        for _, o in ipairs(choices) do if o.text == 'Завантаження…' then sawLoading = true end end
        assert(not sawLoading, 'typeFilter must preserve cached types during background index rebuild when indexedRevision > 0')
        assert(OldKraken.perfStats['wk.recipes.chg.typeScan'] == nil, 'typeFilter must not spawn parallel global typeScan while index is rebuilding')
        -- Bump indexRevision again mid-scan
        assert(OldKraken.WorkshopRecipes:ImportSnapshot('Smith Mon', {
            { recipe = 20008, item = 88002, profession = 164, seen = 1700000050, name = 'Smith Plate 6', product = 'BS Plate' }
        }, false, true))
        flushTimers()
        assert(rv.count:GetText():find('Знайдено: 7 ', 1, true), 'mid-scan indexRevision bump must retry and include latest recipe')

        -- 6. Query parsing semantics: item:, recipe:, and chunked text search
        OldKraken.WorkshopRecipes:ShowMasters(88003, 0)
        flushTimers()
        assert(rv.count:GetText():find('Знайдено: 1 ', 1, true), 'item:88003 query must match 1 record')
        OldKraken.WorkshopRecipes:Show(true)
        rv.query:SetText('recipe:20002')
        rv.query.scripts.OnEnterPressed(rv.query)
        flushTimers()
        assert(rv.count:GetText():find('Знайдено: 1 ', 1, true), 'recipe:20002 query must match 1 record')

        -- 7. ensureRecipeIndex seeds masterRecipeCountCache so Masters view avoids bucketCacheMiss/rescan
        scope.records['Dual Mon'] = { timestamp = 1700000000, list = { { id = 164, rank = 300, maximum = 300 } } }
        scope.records['Smith Mon'] = { timestamp = 1700000000, list = { { id = 164, rank = 300, maximum = 300 } } }
        OldKraken:Fire('WORKSHOP_PROFESSIONS_CHANGED')
        assert(OldKraken.WorkshopRecipes:ImportSnapshot('Smith Mon', {
            { recipe = 20010, item = 88002, profession = 164, seen = 1700000070, name = 'Smith Plate 7', product = 'BS Plate' }
        }, false, true))
        OldKraken.WorkshopRecipes:ShowProfession(164)
        flushTimers()
        assert(_G.masterRecipeCountCache == nil, 'ensureRecipeIndex must not create global _G.masterRecipeCountCache')
        OldKraken.perfStats = {}
        rv.masterTab.scripts.OnClick(rv.masterTab)
        flushTimers()
        local countsStat = OldKraken.perfStats['wk.recipes.masters.counts']
        local missStat = OldKraken.perfStats['wk.recipes.masters.counts.bucketCacheMiss']
        local scanStat = OldKraken.perfStats['wk.recipes.masters.counts.scanned']
        assert(countsStat and countsStat.calls == 1 and countsStat.items >= 2, 'expected at least 2 masters counted on Masters view')
        assert(missStat and missStat.items == 0, 'expected 0 bucketCacheMiss after ensureRecipeIndex, got ' .. tostring(missStat and missStat.items))
        assert(scanStat and scanStat.items == 0, 'expected 0 scanned items in masters.counts after ensureRecipeIndex, got ' .. tostring(scanStat and scanStat.items))

        -- 8. Regression: unknown item in ensureRecipeIndex must register BOTH kProf and kAll for BoP invalidation
        local unknownBop = false
        local prevItemInfo = C_Item.GetItemInfo
        C_Item.GetItemInfo = function(id)
            if id == 88999 then
                if not unknownBop then return nil end
                return 'BoP Unknown Craft', nil, nil, nil, nil, 'Consumable', 'Potion', 1, '', 134400, 0, 0, 0, 1
            end
            return prevItemInfo(id)
        end
        assert(OldKraken.WorkshopRecipes:ImportSnapshot('Solo BoP', {
            { recipe = 29999, item = 88999, profession = 164, seen = 1700000090, name = 'Solo BoP Craft', product = 'BoP Unknown Craft' }
        }, false, true))
        OldKraken.WorkshopRecipes:RefreshPanel()
        flushTimers()
        -- Before item data resolves, both kProf (164) and kAll (nil -> 0) count 1 recipe for Solo BoP
        OldKraken.WorkshopRecipes:ShowMemberProfession('Solo BoP', 164)
        rv.query:SetText('zzz_nomatch_zzz')
        rv.query.scripts.OnEnterPressed(rv.query)
        flushTimers()
        assert(rv.detailTitle:GetText() == 'Нічого не знайдено', 'kProf must initially count unknown recipe as 1')
        local vAll = OldKraken.WorkshopRecipes:CaptureView()
        vAll.viewOwner = 'Solo BoP'; vAll.professionContext = nil; vAll.tab = 'recipes'; vAll.query = 'zzz_nomatch_zzz'; vAll.offset = 0
        OldKraken.WorkshopRecipes:RestoreView(vAll)
        flushTimers()
        assert(rv.detailTitle:GetText() == 'Нічого не знайдено', 'kAll must initially count unknown recipe as 1')

        -- Now item 88999 resolves as BoP (bindType=1) and fires GET_ITEM_INFO_RECEIVED
        unknownBop = true
        for _, f in ipairs(frames) do
            if f.events and f.events.GET_ITEM_INFO_RECEIVED and f.scripts and f.scripts.OnEvent then
                f.scripts.OnEvent(f, 'GET_ITEM_INFO_RECEIVED', 88999, true)
            end
        end
        flushTimers()
        -- Both kProf (164) and kAll (0) must invalidate and drop to 0
        OldKraken.WorkshopRecipes:ShowMemberProfession('Solo BoP', 164)
        rv.query:SetText('zzz_nomatch_zzz')
        rv.query.scripts.OnEnterPressed(rv.query)
        flushTimers()
        assert(rv.detailTitle:GetText() == 'Рецепти не синхронізовані', 'kProf must invalidate to 0 after BoP resolution')
        OldKraken.WorkshopRecipes:RestoreView(vAll)
        flushTimers()
        assert(rv.detailTitle:GetText() == 'Рецепти не синхронізовані', 'kAll must invalidate to 0 after BoP resolution')

        -- 9. Race regression: GET_ITEM_INFO_RECEIVED arriving mid-ensureRecipeIndex must prevent publishing stale masterCounts
        unknownBop = false
        local raceItemLookups = 0
        assert(OldKraken.WorkshopRecipes:ImportSnapshot('Race BoP', {
            { recipe = 29998, item = 88998, profession = 164, seen = 1700000095, name = 'Race BoP Craft', product = 'Race BoP Item' }
        }, false, true))
        local prevGetInfo2 = C_Item.GetItemInfo
        C_Item.GetItemInfo = function(id)
            if id == 88998 then
                raceItemLookups = raceItemLookups + 1
                if not unknownBop then return nil end
                return 'Race BoP Item', nil, nil, nil, nil, 'Consumable', 'Potion', 1, '', 134400, 0, 0, 0, 1
            end
            return prevGetInfo2(id)
        end
        OldKraken.WorkshopRecipes:RefreshPanel()
        -- Step timer chunks until ensureRecipeIndex has actually queried item 88998 while still unknown
        while #timers > 0 and raceItemLookups == 0 do
            local batch = timers; timers = {}
            for _, fn in ipairs(batch) do fn() end
        end
        assert(raceItemLookups >= 1, 'ensureRecipeIndex must query item 88998 before mid-index event')
        assert(#timers > 0, 'ensureRecipeIndex must still have pending chunks when mid-index event fires')
        -- Now item 88998 resolves as BoP MID-INDEX-SCAN before ensureRecipeIndex completes
        unknownBop = true
        for _, f in ipairs(frames) do
            if f.events and f.events.GET_ITEM_INFO_RECEIVED and f.scripts and f.scripts.OnEvent then
                f.scripts.OnEvent(f, 'GET_ITEM_INFO_RECEIVED', 88998, true)
            end
        end
        -- Finish ensureRecipeIndex scan
        flushTimers()
        -- Both kProf (164) and kAll (0) must report 0 cached recipes (stale masterCounts must NOT be published)
        OldKraken.WorkshopRecipes:ShowMemberProfession('Race BoP', 164)
        rv.query:SetText('zzz_nomatch_zzz')
        rv.query.scripts.OnEnterPressed(rv.query)
        flushTimers()
        assert(rv.detailTitle:GetText() == 'Рецепти не синхронізовані', 'kProf must be 0 when item resolved as BoP mid-index')
        local vRaceAll = OldKraken.WorkshopRecipes:CaptureView()
        vRaceAll.viewOwner = 'Race BoP'; vRaceAll.professionContext = nil; vRaceAll.tab = 'recipes'; vRaceAll.query = 'zzz_nomatch_zzz'; vRaceAll.offset = 0
        OldKraken.WorkshopRecipes:RestoreView(vRaceAll)
        flushTimers()
        assert(rv.detailTitle:GetText() == 'Рецепти не синхронізовані', 'kAll must be 0 when item resolved as BoP mid-index')

        C_Item.GetItemInfo = prevItemInfo

        OldKraken.perfStats = {}
        OldKraken.WorkshopRecipes:Show(true)
        rv.query:SetText('Smith Sword')
        rv.query.scripts.OnEnterPressed(rv.query)
        flushTimers()
        assert(OldKraken.perfStats['wk.recipes.scan'] and OldKraken.perfStats['wk.recipes.scan'].calls >= 1,
            'text search must still use chunked scanCachedRecords')
        assert(rv.count:GetText():find('Знайдено: 1 ', 1, true), 'text search must find Smith Sword')

        -- 7. Completed chunked search clears searchJob so deferred rebuild works for item:/text queries
        OldKraken.WorkshopRecipes:ShowMasters(88003, 0)
        flushTimers()
        assert(rv.count:GetText():find('Знайдено: 1 ', 1, true), 'item:88003 must initially match 1 record')
        rv:Hide()
        assert(OldKraken.WorkshopRecipes:ImportSnapshot('Smith Two', {
            { recipe = 20009, item = 88003, profession = 164, seen = 1700000060, name = 'Smith Sword 2', product = 'BS Sword' }
        }, false, true))
        flushTimers()
        OldKraken.WorkshopRecipes:Show()
        flushTimers()
        assert(rv.count:GetText():find('Знайдено: 2 ', 1, true), 'deferred rebuild after completed item: search must include new record')

        OldKraken.WorkshopRecipes:Show(true)
        rv.query:SetText('Smith Sword')
        rv.query.scripts.OnEnterPressed(rv.query)
        flushTimers()
        assert(rv.count:GetText():find('Знайдено: 2 ', 1, true), 'text search must match 2 Smith Sword records')
        rv:Hide()
        assert(OldKraken.WorkshopRecipes:ImportSnapshot('Smith Three', {
            { recipe = 20010, item = 88003, profession = 164, seen = 1700000070, name = 'Smith Sword 3', product = 'BS Sword' }
        }, false, true))
        flushTimers()
        OldKraken.WorkshopRecipes:Show()
        flushTimers()
        assert(rv.count:GetText():find('Знайдено: 3 ', 1, true), 'deferred rebuild after completed text search must include new record')

        -- 8. RestoreView restores exactMasterQuery before deciding rebuildOnRecipes
        OldKraken.WorkshopRecipes:ShowMasters(88003, 0)
        flushTimers()
        assert(rv.count:GetText():find('Знайдено: 3 ', 1, true))
        local capturedExact = OldKraken.WorkshopRecipes:CaptureView()
        assert(capturedExact and capturedExact.exactMasterQuery == 'item:88003', 'CaptureView must preserve exactMasterQuery')
        OldKraken.WorkshopRecipes:Show(true)
        flushTimers()
        assert(not rv.count:GetText():find('Знайдено: 3 ', 1, true), 'Show(true) must leave exactMasterQuery view')
        OldKraken.WorkshopRecipes:RestoreView(capturedExact)
        flushTimers()
        assert(rv.count:GetText():find('Знайдено: 3 ', 1, true), 'RestoreView must restore exactMasterQuery result set instead of general recipes')

        -- 9. Unfiltered all-recipes fast-path round-robins across professions so 5000+ recipes in one prof cannot starve others
        for chunk = 1, 3 do
            local bulkTailor = {}
            for i = 1, 2000 do
                local rid = 40000 + (chunk - 1) * 2000 + i
                bulkTailor[i] = { recipe = rid, item = 99000 + rid, profession = 197, seen = 1700000100, name = 'Tailor Bulk ' .. rid, product = 'Tailor Cloth' }
            end
            assert(OldKraken.WorkshopRecipes:ImportSnapshot('Tailor ' .. chunk, bulkTailor, false, true))
        end
        flushTimers()
        OldKraken.WorkshopRecipes:Show(true)
        flushTimers()
        choices = {}
        dd.dropdown(dd, 1)
        local weaponOpt = nil
        for _, o in ipairs(choices) do if o.value == 'weapon' then weaponOpt = o; break end end
        assert(weaponOpt, 'weapon type filter option must be available')
        weaponOpt.func()
        flushTimers()
        assert(rv.count:GetText():find('Знайдено: 3 ', 1, true), 'all-recipes fast-path must round-robin professions instead of starving Blacksmithing weapons')

        -- 10. globalTypeCache skips redundant typeScanJob on Show(true), and viewOwner typeScanJob does not restart on itemDataRevision
        OldKraken.WorkshopRecipes:ShowProfession(164)
        flushTimers()
        local itemFrame
        for _, f in ipairs(frames) do
            if f.events and f.events.GET_ITEM_INFO_RECEIVED and f.scripts and f.scripts.OnEvent then itemFrame = f; break end
        end
        assert(itemFrame, 'itemFrame must exist')
        OldKraken.perfStats = {}
        OldKraken.WorkshopRecipes:Show(true)
        flushTimers()
        assert(OldKraken.perfStats['wk.recipes.chg.typeScan'] == nil,
            'Show(true) must reuse globalTypeCache without spawning redundant typeScanJob')

        local afterCalls = 0
        local origAfter = C_Timer.After
        C_Timer.After = function(delay, fn)
            afterCalls = afterCalls + 1
            return origAfter(delay, fn)
        end
        OldKraken.WorkshopRecipes:RestoreView({ tab = 'recipes', owner = 'Smith One', results = {}, query = '', offset = 0 })
        -- Simulate GET_ITEM_INFO_RECEIVED firing mid-typeScanJob
        itemFrame.scripts.OnEvent(itemFrame, 'GET_ITEM_INFO_RECEIVED', 88003, true)
        local callsAfterEvent = afterCalls
        choices = {}
        dd.dropdown(dd, 1)
        assert(afterCalls == callsAfterEvent, 'itemDataRevision bump mid-typeScanJob must not restart typeScanJob')
        C_Timer.After = origAfter
        flushTimers()
        assert(OldKraken.perfStats['wk.recipes.chg.typeScan'] and OldKraken.perfStats['wk.recipes.chg.typeScan'].calls == 1,
            'viewOwner typeScanJob must complete in a single pass without restarting on itemDataRevision')

        -- 11. FindMasters shallow copy & cache invalidation
        local m1 = OldKraken.WorkshopRecipes:FindMasters(88003, 20001, 164)
        assert(#m1 >= 1)
        local origFirst = m1[1].name
        table.sort(m1, function(a, b) return a.name > b.name end)
        m1[1].name = 'CORRUPTED'
        local m2 = OldKraken.WorkshopRecipes:FindMasters(88003, 20001, 164)
        assert(m2[1].name == origFirst, 'findMastersCache must return isolated shallow copies')
        -- Stale index (before flushTimers): newly added and deleted masters for recipeID must reflect current people
        assert(OldKraken.WorkshopRecipes:ImportSnapshot('Smith Four', {
            { recipe = 20001, item = 88003, profession = 164, seen = 1700000080, name = 'Smith Sword', product = 'BS Sword' },
        }, false, true))
        local mAdded = OldKraken.WorkshopRecipes:FindMasters(0, 20001, 164)
        local sawFour = false
        for _, m in ipairs(mAdded) do if m.name == 'Smith Four' then sawFour = true end end
        assert(sawFour, 'FindMasters with stale index must fall back to people and include newly added master')
        assert(OldKraken.WorkshopRecipes:ImportSnapshot('Smith Four', {
            { recipe = 20001, item = 88003, profession = 164, seen = 1700000090, name = 'Smith Sword', product = 'BS Sword', deleted = true },
        }, false, true))
        local mDeleted = OldKraken.WorkshopRecipes:FindMasters(0, 20001, 164)
        local stillFour = false
        for _, m in ipairs(mDeleted) do if m.name == 'Smith Four' then stillFour = true end end
        assert(not stillFour, 'FindMasters with stale index must fall back to people and exclude deleted master')
        flushTimers()

        -- 12. Shared per-pass cache avoids repeated GetItemInfo for uncached item across BoP + classify + multiple crafters
        assert(OldKraken.WorkshopRecipes:ImportSnapshot('Mystery One', {
            { recipe = 50001, item = 99988, profession = 164, seen = 1700000001, name = 'Mystery Blade', product = 'Mystery Blade' },
        }, false, true))
        assert(OldKraken.WorkshopRecipes:ImportSnapshot('Mystery Two', {
            { recipe = 50001, item = 99988, profession = 164, seen = 1700000002, name = 'Mystery Blade', product = 'Mystery Blade' },
        }, false, true))
        assert(OldKraken.WorkshopRecipes:ImportSnapshot('Mystery Three', {
            { recipe = 50001, item = 99988, profession = 164, seen = 1700000003, name = 'Mystery Blade', product = 'Mystery Blade' },
        }, false, true))
        flushTimers()
        OldKraken.WorkshopRecipes:Show(true)
        flushTimers()
        local get99988 = 0
        local origGetInfo = C_Item.GetItemInfo
        C_Item.GetItemInfo = function(id)
            if id == 99988 then get99988 = get99988 + 1 end
            return origGetInfo(id)
        end
        GetItemInfo = C_Item.GetItemInfo
        choices = {}
        dd.dropdown(dd, 1)
        local armorOpt
        for _, o in ipairs(choices) do if o.value == 'armor' then armorOpt = o; break end end
        assert(armorOpt)
        get99988 = 0
        armorOpt.func()
        flushTimers()
        assert(get99988 == 1, 'render.filter must query GetItemInfo at most once per pass for uncached item 99988, got ' .. tostring(get99988))

        -- 13. Unknown item 99988 must NOT be permanently cached as other; itemDataRevision refresh must not flash Завантаження...
        C_Item.GetItemInfo = function(id)
            if id == 99988 then
                return 'Mystery Blade', 'link', 2, 1, 0, 'Weapon', 'One-Handed Swords', 1, 'INVTYPE_WEAPON', 1, 0, 2, 7, 0
            end
            return origGetInfo(id)
        end
        GetItemInfo = C_Item.GetItemInfo
        choices = {}; dd.dropdown(dd, 1); choices[1].func(); flushTimers()
        itemFrame.scripts.OnEvent(itemFrame, 'GET_ITEM_INFO_RECEIVED', 99988, true)
        choices = {}; dd.dropdown(dd, 1)
        local sawLoading = false
        for _, o in ipairs(choices) do if o.text == 'Завантаження…' then sawLoading = true end end
        assert(not sawLoading, 'itemDataRevision refresh on same contextKey must keep cached types instead of flashing Завантаження…')
        flushTimers()
        rv.query:SetText('Mystery Blade')
        rv.query.scripts.OnTextChanged(rv.query, true)
        flushTimers()
        choices = {}; dd.dropdown(dd, 1)
        local weaponOpt2
        for _, o in ipairs(choices) do if o.value == 'weapon' then weaponOpt2 = o; break end end
        assert(weaponOpt2)
        weaponOpt2.func()
        flushTimers()
        assert(rv.count:GetText():find('Знайдено: 1 ', 1, true), 'resolved weapon 99988 must match weapon filter')

        -- 14. Unfiltered all-recipes fast-path includes distinct recipes first so high-crafter-count recipes cannot crowd out rare types
        -- Add 5,500 duplicate-crafter entries for a single potion recipe in Alchemy (171), plus 1 distinct weapon recipe in 171/164
        for ownerIdx = 1, 55 do
            local batch = {}
            for rIdx = 1, 100 do
                local rid = 60000 + rIdx
                batch[rIdx] = { recipe = rid, item = 88001, profession = 171, seen = 1700000200, name = 'Common Alch ' .. rIdx, product = 'Iron Plate' }
            end
            assert(OldKraken.WorkshopRecipes:ImportSnapshot('AlchDup' .. ownerIdx, batch, false, true))
        end
        assert(OldKraken.WorkshopRecipes:ImportSnapshot('RareFlask', {
            { recipe = 69999, item = 99988, profession = 171, seen = 1700000200, name = 'Rare Sword', product = 'Mystery Blade' },
        }, false, true))
        flushTimers()
        OldKraken.WorkshopRecipes:Show(true)
        flushTimers()
        choices = {}; dd.dropdown(dd, 1)
        local weaponOpt3
        for _, o in ipairs(choices) do if o.value == 'weapon' then weaponOpt3 = o; break end end
        assert(weaponOpt3)
        weaponOpt3.func()
        flushTimers()
        assert(rv.count:GetText():find('Rare', 1, true) or rv.count:GetText():find('Знайдено: 4 ', 1, true),
            'all-recipes fast-path must include distinct rare recipe 69999 despite 5500 duplicate crafter entries')
    ''')


def test_perf_boot_once_and_startup_spans():
    # 1. Missing or invalid _perfBootOnce values leave perfEnabled false without errors
    for invalid_expr in (
        'nil',
        '"not_a_table"',
        '{}',
        '{ settings = "not_a_table" }',
        '{ settings = {} }',
        '{ settings = { _perfBootOnce = false } }',
        '{ settings = { _perfBootOnce = "true" } }',
        '{ settings = { _perfBootOnce = 1 } }',
    ):
        lua = LuaRuntime(unpack_returned_tuples=True)
        lua.globals()._CORE = CORE
        lua.execute(
            f'''
            OldKrakenDB = {invalid_expr}
            local frames = {{}}
            function CreateFrame()
                local f = {{ scripts = {{}}, registered = {{}} }}
                function f:RegisterEvent(e) self.registered[e] = true end
                function f:UnregisterEvent(e) self.registered[e] = nil end
                function f:SetScript(name, fn) self.scripts[name] = fn end
                frames[#frames + 1] = f
                return f
            end
            function print() end
            local tick = 100
            function debugprofilestop() tick = tick + 2.5; return tick end
            OldKraken = {{}}
            _frames = frames
            '''
        )
        lua.execute(LOCALE)
        lua.execute("assert(loadstring(_CORE))('OldKraken')")
        lua.execute(
            '''
            local sawPerfDuringInit = nil
            OldKraken.Database = {
                Initialize = function()
                    sawPerfDuringInit = OldKraken.perfEnabled
                    if type(OldKrakenDB) ~= 'table' then OldKrakenDB = {} end
                    OldKraken.DB = OldKrakenDB
                end
            }
            local coreFrame = _frames[#_frames]
            coreFrame.scripts.OnEvent(coreFrame, 'ADDON_LOADED', 'OldKraken')
            assert(sawPerfDuringInit == false, 'perfEnabled must stay false for invalid _perfBootOnce')
            assert(OldKraken.perfEnabled == false)
            assert(OldKraken.perfStats['init.db'] == nil)
            assert(OldKraken.perfStats['init.initialized'] == nil)
            '''
        )

    # 2 & 3. _perfBootOnce == true enables profiler BEFORE Database.Initialize(), clears flag,
    # records init.db / init.initialized, and does not re-enable on subsequent reload
    lua = LuaRuntime(unpack_returned_tuples=True)
    lua.globals()._CORE = CORE
    lua.execute(
        '''
        printed = {}
        function print(...)
            local parts = {}
            for i = 1, select('#', ...) do parts[#parts + 1] = tostring(select(i, ...)) end
            printed[#printed + 1] = table.concat(parts, ' ')
        end
        local frames = {}
        function CreateFrame()
            local f = { scripts = {}, registered = {} }
            function f:RegisterEvent(e) self.registered[e] = true end
            function f:UnregisterEvent(e) self.registered[e] = nil end
            function f:SetScript(name, fn) self.scripts[name] = fn end
            frames[#frames + 1] = f
            return f
        end
        local tick = 100
        function debugprofilestop() tick = tick + 3.5; return tick end
        OldKrakenDB = { settings = { language = 'ukUA', _perfBootOnce = true } }
        OldKraken = {}
        _frames = frames
        '''
    )
    lua.execute(LOCALE)
    lua.execute("assert(loadstring(_CORE))('OldKraken')")
    lua.execute(
        '''
        local sawPerfBeforeInit = nil
        local sawFlagClearedBeforeInit = nil
        local initFired = false
        OldKraken:On('INITIALIZED', function() initFired = true end)
        OldKraken.Database = {
            Initialize = function()
                sawPerfBeforeInit = OldKraken.perfEnabled
                sawFlagClearedBeforeInit = (OldKrakenDB.settings._perfBootOnce == nil)
                OldKraken.DB = OldKrakenDB
            end
        }
        local coreFrame = _frames[#_frames]
        -- Pre-populate stale entry to ensure perfStats is reset cleanly
        OldKraken.perfStats = { stale = { calls = 9, total = 99, max = 99, over5 = 9, over10 = 9, over50 = 9 } }
        coreFrame.scripts.OnEvent(coreFrame, 'ADDON_LOADED', 'OldKraken')
        assert(sawPerfBeforeInit == true, 'perfEnabled must be true before Database.Initialize()')
        assert(sawFlagClearedBeforeInit == true, '_perfBootOnce must be cleared before Database.Initialize()')
        assert(initFired == true)
        assert(OldKraken.perfStats.stale == nil, 'perfStats must be reset on _perfBootOnce')
        assert(OldKraken.perfStats['init.db'] and OldKraken.perfStats['init.db'].calls == 1)
        assert(OldKraken.perfStats['init.initialized'] and OldKraken.perfStats['init.initialized'].calls == 1)
        assert(OldKrakenDB.settings._perfBootOnce == nil)
        OldKraken:PerfReport()
        local out = table.concat(printed, '\\n')
        assert(out:find('init.db: calls=1', 1, true), 'PerfReport must include init.db')
        assert(out:find('init.initialized: calls=1', 1, true), 'PerfReport must include init.initialized')

        -- Simulate next reload: fresh Core.lua load with the same OldKrakenDB
        OldKraken = {}
        for i = #_frames, 1, -1 do _frames[i] = nil end
        '''
    )
    lua.execute(LOCALE)
    lua.execute("assert(loadstring(_CORE))('OldKraken')")
    lua.execute(
        '''
        local sawPerfSecondLoad = nil
        OldKraken.Database = {
            Initialize = function()
                sawPerfSecondLoad = OldKraken.perfEnabled
                OldKraken.DB = OldKrakenDB
            end
        }
        local coreFrame = _frames[#_frames]
        coreFrame.scripts.OnEvent(coreFrame, 'ADDON_LOADED', 'OldKraken')
        assert(sawPerfSecondLoad == false, 'second reload must not auto-enable profiler without explicit _perfBootOnce')
        assert(OldKraken.perfEnabled == false)
        '''
    )

    # 4 & 5. Handler spans (including early returns) and wk.import without duplicating comm.recv
    lua = LuaRuntime(unpack_returned_tuples=True)
    lua.globals()._CORE = CORE
    lua.execute(
        '''
        now = 1000
        serverNow = 1700000000
        function GetTime() return now end
        function GetServerTime() return serverNow end
        function IsInGuild() return true end
        function GetGuildInfo() return 'Kraken' end
        function UnitName() return 'Alice' end
        function GetRealmName() return 'Forever' end
        function strsplit(sep, s)
            local out = {}
            local start = 1
            while true do
                local idx = s:find(sep, start, true)
                if not idx then
                    out[#out + 1] = s:sub(start)
                    break
                end
                out[#out + 1] = s:sub(start, idx - 1)
                start = idx + #sep
            end
            return unpack(out)
        end
        local tick = 100
        function debugprofilestop() tick = tick + 1.25; return tick end
        local frames = {}
        function CreateFrame()
            local f = { scripts = {}, registered = {} }
            function f:RegisterEvent(e) self.registered[e] = true end
            function f:UnregisterEvent(e) self.registered[e] = nil end
            function f:SetScript(name, fn) self.scripts[name] = fn end
            function f:IsShown() return false end
            function f:IsVisible() return false end
            frames[#frames + 1] = f
            return f
        end
        function print() end
        C_ChatInfo = {
            RegisterAddonMessagePrefix = function() return true end,
            SendAddonMessage = function() return 0 end,
        }
        OldKraken = { version = '0.5.12' }
        _frames = frames
        '''
    )
    lua.execute(DB)
    lua.execute(LOCALE)
    lua.execute("assert(loadstring(_CORE))('OldKraken')")
    lua.execute(COMM)
    lua.execute(WORKSHOP)
    lua.execute(RECIPES)
    lua.execute(SYNC)
    lua.execute(
        '''
        OldKrakenDB = { settings = { _perfBootOnce = true } }
        local coreFrame = _frames[1]
        coreFrame.scripts.OnEvent(coreFrame, 'ADDON_LOADED', 'OldKraken')
        assert(OldKraken.perfEnabled == true)

        -- Communication OnEvent: PLAYER_LOGIN -> comm.event; CHAT_MSG_ADDON -> comm.recv only (not comm.event)
        local commFrame = _frames[2]
        local beforeCommEvent = (OldKraken.perfStats['comm.event'] and OldKraken.perfStats['comm.event'].calls) or 0
        commFrame.scripts.OnEvent(commFrame, 'PLAYER_LOGIN')
        assert(OldKraken.perfStats['comm.event'].calls == beforeCommEvent + 1)
        commFrame.scripts.OnEvent(commFrame, 'CHAT_MSG_ADDON', 'OLDKRKN', 'bad', 'GUILD', 'Bob')
        assert(OldKraken.perfStats['comm.event'].calls == beforeCommEvent + 1, 'CHAT_MSG_ADDON must not record comm.event')
        assert(OldKraken.perfStats['comm.recv'] and OldKraken.perfStats['comm.recv'].calls == 1)

        -- Communication OnEvent early return when C_ChatInfo is unavailable
        local savedChatInfo = C_ChatInfo
        C_ChatInfo = nil
        commFrame.scripts.OnEvent(commFrame, 'PLAYER_LOGIN')
        C_ChatInfo = savedChatInfo
        assert(OldKraken.perfStats['comm.event'].calls == beforeCommEvent + 2, 'early return must still finish comm.event')

        -- WorkshopRecipes events & itemEvents (connects WorkshopRecipes so ImportSnapshot is active)
        for _, f in ipairs(_frames) do
            if f.registered['GET_ITEM_INFO_RECEIVED'] and f.registered['ITEM_DATA_LOAD_RESULT'] then
                f.scripts.OnEvent(f, 'GET_ITEM_INFO_RECEIVED', 2001, true)
            elseif f.registered['TRADE_SKILL_SHOW'] and f.registered['SPELLS_CHANGED'] then
                f.scripts.OnEvent(f, 'GUILD_ROSTER_UPDATE')
            elseif f.registered['PLAYER_LOGIN'] and f.registered['GUILD_ROSTER_UPDATE'] and f.registered['SKILL_LINES_CHANGED'] then
                f.scripts.OnEvent(f, 'GUILD_ROSTER_UPDATE')
            elseif f.registered['PLAYER_LOGIN'] and f.registered['PLAYER_GUILD_UPDATE'] and f.registered['GUILD_ROSTER_UPDATE'] then
                f.scripts.OnEvent(f, 'GUILD_ROSTER_UPDATE')
            end
        end
        assert(OldKraken.perfStats['wk.recipes.itemEvent'] and OldKraken.perfStats['wk.recipes.itemEvent'].calls >= 1)
        assert(OldKraken.perfStats['wk.recipes.event'] and OldKraken.perfStats['wk.recipes.event'].calls >= 1)
        assert(OldKraken.perfStats['wk.event'] and OldKraken.perfStats['wk.event'].calls >= 1)
        assert(OldKraken.perfStats['wk.sync.event'] and OldKraken.perfStats['wk.sync.event'].calls >= 1)

        -- WorkshopRecipes ImportSnapshot early return (false) and valid import (true)
        assert(OldKraken.WorkshopRecipes:ImportSnapshot('Alice', {}, false, true) == false)
        assert(OldKraken.perfStats['wk.import'] and OldKraken.perfStats['wk.import'].calls == 1)
        assert(OldKraken.WorkshopRecipes:ImportSnapshot('Bob', {
            { recipe = 1001, item = 2001, profession = 164, seen = serverNow, name = 'Test Blade', product = 'Test Blade' },
        }, false, true) == true)
        assert(OldKraken.perfStats['wk.import'].calls == 2)
        '''
    )


def test_workshop_recipes_master_count_cache_scope_and_dirty_invalidation():
    mod = runpy.run_path(str(ROOT / 'tests/test_workshop_orders.py'))
    make_client = mod['client']
    c = make_client('Alice', embedded=True)
    c.execute('''
        local timers = {}
        C_Timer.After = function(_, fn) timers[#timers + 1] = fn end
        local function flushTimers()
            local guard = 0
            while #timers > 0 do
                guard = guard + 1; assert(guard < 5000)
                local batch = timers; timers = {}
                for _, fn in ipairs(batch) do fn() end
            end
        end

        local item94001Known = false
        C_Item = C_Item or {}
        local prevGetItemInfo = C_Item.GetItemInfo
        GetItemInfo = nil
        C_Item.GetItemInfo = function(id)
            if id == 94000 then
                return 'Known Craft', nil, 1, 1, 1, 'Trade Goods', 'Parts', 20, '', 134400, 0, 7, 0, 0
            elseif id == 94001 then
                if not item94001Known then return nil end
                return 'Dirty BoP Craft', nil, 4, 1, 1, 'Armor', 'Plate', 1, 'INVTYPE_CHEST', 134400, 0, 4, 4, 1
            elseif id == 94002 then
                return 'Second Known Craft', nil, 1, 1, 1, 'Trade Goods', 'Parts', 20, '', 134400, 0, 7, 0, 0
            end
            return prevGetItemInfo and prevGetItemInfo(id) or nil
        end

        debugprofilestop = function() return 10 end
        OldKraken.perfEnabled = true
        OldKraken.perfStats = {}
        function OldKraken:PerfRecord(label, elapsedMs, itemCount)
            local s = self.perfStats[label] or { calls = 0, total = 0, items = 0 }
            s.calls = s.calls + 1
            s.total = s.total + (elapsedMs or 0)
            s.items = s.items + (itemCount or 0)
            self.perfStats[label] = s
        end

        GetNumGuildMembers = function() return 3 end
        GetGuildRosterInfo = function(i)
            if i == 1 then return 'Dual Mon', 'Officer', 1, 60, 'Mage', '', '', '', true, 0, 'MAGE'
            elseif i == 2 then return 'Empty Mon', 'Member', 2, 60, 'Warrior', '', '', '', true, 0, 'WARRIOR'
            elseif i == 3 then return 'Dirty Mon', 'Member', 2, 60, 'Priest', '', '', '', true, 0, 'PRIEST'
            end
        end

        local scope = OldKraken.DB.workshop.guilds['Realm\\001Guild']
        scope.recipes['Dual Mon'] = {
            [94101] = { recipe = 94101, item = 94000, profession = 164, seen = 1700000100, name = 'Known Recipe', product = 'Known Craft' },
        }
        scope.recipes['Empty Mon'] = {}
        scope.recipes['Dirty Mon'] = {
            [94102] = { recipe = 94102, item = 94001, profession = 164, seen = 1700000100, name = 'Unknown Recipe', product = '' },
        }
        scope.records['Dual Mon'] = { timestamp = 1700000100, list = { { id = 164, rank = 300, maximum = 300 } } }
        scope.records['Empty Mon'] = { timestamp = 1700000100, list = { { id = 164, rank = 300, maximum = 300 } } }
        scope.records['Dirty Mon'] = { timestamp = 1700000100, list = { { id = 164, rank = 300, maximum = 300 } } }
        OldKraken:Fire('WORKSHOP_PROFESSIONS_CHANGED')

        -- 1. Complete ensureRecipeIndex with unknown item 94001 at matching itemDataRevision
        OldKraken.WorkshopRecipes:Show()
        flushTimers()
        assert(_G.masterRecipeCountCache == nil, 'completion callback must not create global _G.masterRecipeCountCache')

        local rv = OldKraken.UIHub.pages.workshop.frame.recipesView
        local function clickMaster(name)
            for _, row in ipairs(frames) do
                if type(row.entry) == 'table' and row.entry.name == name and row:IsShown() and row.scripts and row.scripts.OnClick then
                    row.scripts.OnClick(row)
                    return true
                end
            end
            return false
        end

        -- 2. First Masters render uses seeded file-local cache & complete=true fast path (0 misses, 0 scans)
        OldKraken.perfStats = {}
        OldKraken.WorkshopRecipes:SelectTab('masters')
        flushTimers()
        local counts1 = OldKraken.perfStats['wk.recipes.masters.counts']
        local miss1 = OldKraken.perfStats['wk.recipes.masters.counts.bucketCacheMiss']
        local scan1 = OldKraken.perfStats['wk.recipes.masters.counts.scanned']
        assert(counts1 and counts1.calls == 1 and counts1.items == 3, 'all 3 masters must be counted')
        assert(miss1 and miss1.items == 0, 'seeded cache + complete=true fast path must have 0 bucketCacheMiss, got ' .. tostring(miss1 and miss1.items))
        assert(scan1 and scan1.items == 0, 'seeded cache + complete=true fast path must have 0 scanned items, got ' .. tostring(scan1 and scan1.items))
        assert(clickMaster('Dual Mon') and rv.detailInfo:GetText():find('Збережено рецептів: 1', 1, true))
        assert(clickMaster('Empty Mon') and rv.detailInfo:GetText():find('Рецепти ще не синхронізовані', 1, true))
        assert(clickMaster('Dirty Mon') and rv.detailInfo:GetText():find('Збережено рецептів: 1', 1, true))

        -- 3. Repeated lookup reuses cache without rescanning
        OldKraken.perfStats = {}
        OldKraken.WorkshopRecipes:RefreshPanel()
        assert(OldKraken.perfStats['wk.recipes.masters.counts.bucketCacheMiss'].items == 0)
        assert(OldKraken.perfStats['wk.recipes.masters.counts.scanned'].items == 0)

        -- 4. Positive dirty-bucket invalidation & rescan:
        --    Resolve item 94001 as BoP and fire GET_ITEM_INFO_RECEIVED -> invalidates Dirty Mon bucket and sets dirty[key]=true
        local itemFrame
        for _, f in ipairs(frames) do
            if f.events and f.events.GET_ITEM_INFO_RECEIVED and f.scripts and f.scripts.OnEvent then
                itemFrame = f
                break
            end
        end
        assert(itemFrame ~= nil, 'itemEvents frame must exist')
        item94001Known = true
        itemFrame.scripts.OnEvent(itemFrame, 'GET_ITEM_INFO_RECEIVED', 94001, true)

        -- First subsequent count lookup must run fallback rescan for Dirty Mon only and clear dirty
        OldKraken.perfStats = {}
        OldKraken.WorkshopRecipes:RefreshPanel()
        local missDirty = OldKraken.perfStats['wk.recipes.masters.counts.bucketCacheMiss']
        local scanDirty = OldKraken.perfStats['wk.recipes.masters.counts.scanned']
        assert(missDirty and missDirty.items == 1, 'dirty bucket must trigger 1 fallback rescan, got ' .. tostring(missDirty and missDirty.items))
        assert(scanDirty and scanDirty.items == 1, 'dirty bucket rescan must scan Dirty Mon 1 record, got ' .. tostring(scanDirty and scanDirty.items))
        assert(clickMaster('Dirty Mon') and rv.detailInfo:GetText():find('Рецепти ще не синхронізовані', 1, true),
            'Dirty Mon count must update from 1 to 0 after BoP resolution')

        -- Second subsequent lookup must reuse updated cache without rescanning
        OldKraken.perfStats = {}
        OldKraken.WorkshopRecipes:RefreshPanel()
        assert(OldKraken.perfStats['wk.recipes.masters.counts.bucketCacheMiss'].items == 0, 'cleared dirty bucket must hit warm cache on next lookup')
        assert(OldKraken.perfStats['wk.recipes.masters.counts.scanned'].items == 0)

        -- 5. Cancelled/superseded indexJob must not publish stale counts
        local indexChangedCount = 0
        OldKraken:On('WORKSHOP_INDEX_CHANGED', function()
            indexChangedCount = indexChangedCount + 1
        end)
        assert(OldKraken.WorkshopRecipes:ImportSnapshot('Dual Mon', {
            { recipe = 94103, item = 94002, profession = 164, seen = 1700000200, name = 'Second Recipe', product = 'Second Known Craft' }
        }, false, true))
        OldKraken.WorkshopRecipes:SelectTab('recipes')
        assert(#timers > 0, 'new indexJob must be scheduled')
        local staleTimers = timers
        timers = {}
        -- Cancel in-flight indexJob via guild switch (PLAYER_GUILD_UPDATE -> connect()) before completion
        local origGetGuildInfo = GetGuildInfo
        local guildFrames = {}
        for _, f in ipairs(frames) do
            if f.events and f.events.PLAYER_GUILD_UPDATE and f.scripts and f.scripts.OnEvent then
                guildFrames[#guildFrames + 1] = f
            end
        end
        assert(#guildFrames > 0, 'guild event frames must exist')
        local function fireGuildUpdate()
            for _, f in ipairs(guildFrames) do
                f.scripts.OnEvent(f, 'PLAYER_GUILD_UPDATE')
            end
        end
        GetGuildInfo = function() return 'Guild2' end
        fireGuildUpdate()
        GetGuildInfo = origGetGuildInfo
        fireGuildUpdate()
        OldKraken.WorkshopRecipes:Show()
        assert(#timers > 0, 'replacement indexJob must be scheduled after guild switch')
        -- Drain only cancelled job callbacks before the replacement job runs
        local newTimers = timers
        timers = staleTimers
        indexChangedCount = 0
        flushTimers()
        assert(indexChangedCount == 0,
            'cancelled indexJob must not fire WORKSHOP_INDEX_CHANGED, got ' .. tostring(indexChangedCount))
        assert(_G.masterRecipeCountCache == nil, 'cancelled job must not create global _G.masterRecipeCountCache')
        -- Now run only the replacement job callbacks and verify publication
        timers = newTimers
        flushTimers()
        assert(indexChangedCount == 1,
            'replacement indexJob must fire WORKSHOP_INDEX_CHANGED once, got ' .. tostring(indexChangedCount))
        assert(_G.masterRecipeCountCache == nil, 'restarted job must not create global _G.masterRecipeCountCache')
        OldKraken.perfStats = {}
        OldKraken.WorkshopRecipes:SelectTab('masters')
        flushTimers()
        assert(OldKraken.perfStats['wk.recipes.masters.counts.bucketCacheMiss'].items == 0)
        assert(clickMaster('Dual Mon') and rv.detailInfo:GetText():find('Збережено рецептів: 2', 1, true),
            'superseded job must not overwrite updated count (expected 2 for Dual Mon)')

        C_Item.GetItemInfo = prevGetItemInfo
    ''')


def test_workshop_recipes_index_debounce_and_roster_cache():
    mod = runpy.run_path(str(ROOT / 'tests/test_workshop_orders.py'))
    make_client = mod['client']
    c = make_client('Alice', embedded=True)
    c.execute('''
        local timers = {}
        C_Timer.After = function(delay, fn) timers[#timers + 1] = { delay = delay, fn = fn } end
        OldKraken.perfEnabled = true
        OldKraken.perfStats = {}
        function OldKraken:PerfRecord(label, elapsedMs, itemCount)
            local s = self.perfStats[label] or { calls = 0, total = 0, items = 0 }
            s.calls = s.calls + 1
            s.total = s.total + (elapsedMs or 0)
            s.items = s.items + (itemCount or 0)
            self.perfStats[label] = s
        end
        debugprofilestop = function() return 10 end

        local function flushTimers()
            while #timers > 0 do
                local batch = timers
                timers = {}
                for _, item in ipairs(batch) do item.fn() end
            end
        end

        OldKraken.WorkshopRecipes:ImportSnapshot('Alice Mon', {
            { recipe = 3001, item = 99301, profession = 171, seen = 1700000000, name = 'Alch Flask', product = 'Alch Flask' },
        }, false, true)
        OldKraken.WorkshopRecipes:Show()
        flushTimers()

        -- 1. Duplicate ImportSnapshot or seen-only timestamp update within 7 days must not rescan index
        OldKraken.perfStats = {}
        OldKraken.WorkshopRecipes:ImportSnapshot('Alice Mon', {
            { recipe = 3001, item = 99301, profession = 171, seen = 1700000000, name = 'Alch Flask', product = 'Alch Flask' },
        }, false, true)
        OldKraken.WorkshopRecipes:ImportSnapshot('Alice Mon', {
            { recipe = 3001, item = 99301, profession = 171, seen = 1700000100, name = 'Alch Flask', product = 'Alch Flask' },
        }, false, true)
        flushTimers()
        assert(OldKraken.perfStats['wk.recipes.scan'] == nil, 'duplicate or fresh seen-only update must not trigger index rescan')

        -- 2. GUILD_ROSTER_UPDATE when mastersOnline is false must not invalidate recipesCache (render.filter)
        OldKraken.perfStats = {}
        for _, f in ipairs(frames) do
            if f.events and f.events.GUILD_ROSTER_UPDATE and f.scripts and f.scripts.OnEvent then
                f.scripts.OnEvent(f, 'GUILD_ROSTER_UPDATE')
            end
        end
        flushTimers()
        assert(OldKraken.perfStats['wk.recipes.render.filter'] == nil, 'GUILD_ROSTER_UPDATE with mastersOnline=false must not refilter recipesCache')

        -- 3. New recipe during active scan when indexedRevision > 0 schedules a 0.5s debounced rebuild
        OldKraken.WorkshopRecipes:ImportSnapshot('Bob Mon', {
            { recipe = 3002, item = 99302, profession = 171, seen = 1700000200, name = 'Alch Potion', product = 'Alch Potion' },
        }, false, true)
        OldKraken.WorkshopRecipes:RefreshPanel()
        -- First timer is the active scan step; trigger a second change mid-scan
        assert(#timers >= 1)
        OldKraken.WorkshopRecipes:ImportSnapshot('Carol Mon', {
            { recipe = 3003, item = 99303, profession = 171, seen = 1700000300, name = 'Alch Elixir', product = 'Alch Elixir' },
        }, false, true)
        -- Step the initial scan to completion -> must schedule 0.5s debounce timer
        local sawDebounce = false
        for _ = 1, 20 do
            if #timers == 0 then break end
            local batch = timers; timers = {}
            for _, item in ipairs(batch) do
                if item.delay == 0.5 then sawDebounce = true end
                item.fn()
            end
        end
        assert(sawDebounce, 'mid-scan revision bump with indexedRevision > 0 must schedule 0.5s debounce timer')
    ''')


def test_workshop_recipes_r2_fixes():
    mod = runpy.run_path(str(ROOT / 'tests/test_workshop_orders.py'))
    make_client = mod['client']
    c = make_client('Alice', embedded=True)
    c.execute('''
        local timers = {}
        C_Timer.After = function(delay, fn) timers[#timers + 1] = { delay = delay, fn = fn } end
        OldKraken.perfEnabled = true
        OldKraken.perfStats = {}
        function OldKraken:PerfRecord(label, elapsedMs, itemCount)
            local s = self.perfStats[label] or { calls = 0, total = 0, items = 0 }
            s.calls = s.calls + 1
            s.total = s.total + (elapsedMs or 0)
            s.items = s.items + (itemCount or 0)
            self.perfStats[label] = s
        end
        debugprofilestop = function() return 10 end

        local bobOnline = true
        local carolOnline = false
        GetNumGuildMembers = function() return 3 end
        GetGuildRosterInfo = function(i)
            if i == 1 then return 'Alice Mon', 'Officer', 1, 60, 'Mage', '', '', '', true, 0, 'MAGE'
            elseif i == 2 then return 'Bob Mon', 'Member', 2, 60, 'Warrior', '', '', '', bobOnline, 0, 'WARRIOR'
            elseif i == 3 then return 'Carol Mon', 'Member', 2, 60, 'Priest', '', '', '', carolOnline, 0, 'PRIEST'
            end
        end

        local function flushTimers()
            while #timers > 0 do
                local batch = timers
                timers = {}
                for _, item in ipairs(batch) do item.fn() end
            end
        end

        -- 1. storeRecipe: older relayed record with different metadata must NOT overwrite newer record;
        --    equal timestamp allows metadata correction; directOverride bypasses timestamp.
        local now = GetServerTime()
        assert(OldKraken.WorkshopRecipes:ImportSnapshot('Bob Mon', {
            { recipe = 4001, item = 99401, profession = 171, seen = now - 100, name = 'Newer Flask', product = 'Newer Flask' },
        }, true, false))
        assert(OldKraken.WorkshopRecipes:ImportSnapshot('Bob Mon', {
            { recipe = 4001, item = 99402, profession = 171, seen = now - 500, name = 'Older Flask', product = 'Older Flask' },
        }, true, false))
        local scopeKey = 'Realm\\001Guild'
        local bobRec = OldKraken.DB.workshop.guilds[scopeKey].recipes['Bob Mon'][4001]
        assert(bobRec.seen == now - 100 and bobRec.item == 99401 and bobRec.name == 'Newer Flask',
            'older relayed record must not overwrite newer record with different metadata')

        assert(OldKraken.WorkshopRecipes:ImportSnapshot('Bob Mon', {
            { recipe = 4001, item = 99403, profession = 171, seen = now - 100, name = 'Corrected Flask', product = 'Corrected Flask' },
        }, true, false))
        bobRec = OldKraken.DB.workshop.guilds[scopeKey].recipes['Bob Mon'][4001]
        assert(bobRec.seen == now - 100 and bobRec.item == 99403 and bobRec.name == 'Corrected Flask',
            'equal timestamp must allow metadata correction')

        assert(OldKraken.WorkshopRecipes:ImportSnapshot('Bob Mon', {
            { recipe = 4001, item = 99404, profession = 171, seen = now - 600, name = 'Direct Override Flask', product = 'Direct Override Flask' },
        }, false, true))
        bobRec = OldKraken.DB.workshop.guilds[scopeKey].recipes['Bob Mon'][4001]
        assert(bobRec.seen == now - 600 and bobRec.item == 99404 and bobRec.name == 'Direct Override Flask',
            'directOverride must still bypass timestamp')

        -- 2. ensureRecipeIndex: debounce pending must block WORKSHOP_INDEX_CHANGED listeners and render/RefreshPanel
        OldKraken.WorkshopRecipes:Show()
        flushTimers()

        local listenerCalls = 0
        OldKraken:On('WORKSHOP_INDEX_CHANGED', function()
            listenerCalls = listenerCalls + 1
            OldKraken.WorkshopRecipes:GetProfessionSummaries()
        end)

        assert(OldKraken.WorkshopRecipes:ImportSnapshot('Bob Mon', {
            { recipe = 4002, item = 99405, profession = 171, seen = now - 50, name = 'Scan Two', product = 'Scan Two' },
        }, false, true))
        OldKraken.WorkshopRecipes:RefreshPanel()
        assert(#timers >= 1)
        -- Mid-scan bump so indexedRevision ~= indexRevision on completion
        assert(OldKraken.WorkshopRecipes:ImportSnapshot('Carol Mon', {
            { recipe = 4003, item = 99406, profession = 171, seen = now - 40, name = 'Scan Three', product = 'Scan Three' },
        }, false, true))

        OldKraken.perfStats = {}
        listenerCalls = 0
        local debounceTimers = {}
        -- Step only non-0.5s scan timers; capture 0.5s debounce timer without firing it
        for _ = 1, 20 do
            if #timers == 0 then break end
            local batch = timers; timers = {}
            for _, item in ipairs(batch) do
                if item.delay == 0.5 then
                    debounceTimers[#debounceTimers + 1] = item
                else
                    item.fn()
                end
            end
        end
        assert(listenerCalls == 1, 'WORKSHOP_INDEX_CHANGED listener should fire once on first scan completion')
        assert(#debounceTimers == 1, '0.5s debounce timer must be scheduled before WORKSHOP_INDEX_CHANGED fires')
        local scansBeforeWindowCalls = OldKraken.perfStats['wk.recipes.scan'] and OldKraken.perfStats['wk.recipes.scan'].calls or 0

        -- Calls during the 0.5s debounce window must not start an early indexJob
        OldKraken.WorkshopRecipes:RefreshPanel()
        OldKraken.WorkshopRecipes:GetProfessionSummaries()
        local scansDuringWindow = OldKraken.perfStats['wk.recipes.scan'] and OldKraken.perfStats['wk.recipes.scan'].calls or 0
        assert(scansDuringWindow == scansBeforeWindowCalls,
            'calls during 0.5s debounce window must not start early indexJob')
        assert(#timers == 0, 'no extra scan timers should be queued during debounce window')

        -- Fire the 0.5s debounce timer -> rebuilds index once
        for _, item in ipairs(debounceTimers) do item.fn() end
        flushTimers()
        local scansAfterDebounce = OldKraken.perfStats['wk.recipes.scan'] and OldKraken.perfStats['wk.recipes.scan'].calls or 0
        assert(scansAfterDebounce == scansBeforeWindowCalls + 1,
            'index must rebuild once after 0.5s debounce timer fires')
        assert(#OldKraken.WorkshopRecipes:FindMasters(99406, 4003, 171) == 1,
            'rebuilt index after debounce must include latest recipe')

        -- 3. renderBody: when mastersOnline == false, byRecipe representative must not depend on roster online status
        assert(OldKraken.WorkshopRecipes:ImportSnapshot('Bob Mon', {
            { recipe = 4010, item = 99410, profession = 171, seen = now - 200, name = 'Shared Potion', product = 'Shared Potion' },
        }, false, true))
        assert(OldKraken.WorkshopRecipes:ImportSnapshot('Carol Mon', {
            { recipe = 4010, item = 99410, profession = 171, seen = now - 100, name = 'Shared Potion', product = 'Shared Potion' },
        }, false, true))
        OldKraken.WorkshopRecipes:RefreshPanel()
        flushTimers()

        local function getRepresentative(recipeId)
            for _, f in ipairs(frames) do
                if type(f.entry) == 'table' and f.entry.record and f.entry.record.recipe == recipeId then
                    return f.entry.owner
                end
            end
            return nil
        end

        -- Bob Mon is online, Carol Mon is offline, but Carol Mon has newer seen (1700000200 > 1700000100)
        assert(getRepresentative(4010) == 'Carol Mon',
            'with mastersOnline=false, byRecipe must pick newer seen (Carol Mon) regardless of Bob Mon being online, got ' .. tostring(getRepresentative(4010)))

        -- Flip roster online state and force RefreshPanel() -> representative must still be Carol Mon
        bobOnline = false
        carolOnline = true
        for _, f in ipairs(frames) do
            if f.events and f.events.GUILD_ROSTER_UPDATE and f.scripts and f.scripts.OnEvent then
                f.scripts.OnEvent(f, 'GUILD_ROSTER_UPDATE')
            end
        end
        OldKraken.WorkshopRecipes:RefreshPanel()
        flushTimers()
        assert(getRepresentative(4010) == 'Carol Mon',
            'after roster flip with mastersOnline=false, byRecipe representative must remain Carol Mon')
    ''')


def test_workshop_wkrelay_suppression():
    mod = runpy.run_path(str(ROOT / 'tests/test_workshop_orders.py'))
    make_client = mod['client']
    tick = mod['tick']
    relay = make_client('Bob')
    tick(relay)
    relay.execute('''
        local pack = OldKraken.GroupFinder._pack
        local prof_v1 = pack({now - 10, 1, 171, 200, 300})
        local prof_v2 = pack({now, 1, 171, 300, 300})
        local wkrelay_v1 = pack({'Alice Mon', prof_v1})
        local wkrelay_v2 = pack({'Alice Mon', prof_v2})

        handlers.WKPROF('Alice Mon', 'GUILD', prof_v2)
        outgoing = {}

        -- 1. WKQUERY schedules WKRELAY with jitter; does not fire at +1s; stale WKRELAYs do not suppress
        handlers.WKQUERY('Carol Mon', 'GUILD', '')
        handlers.WKRELAY('Relay1 Mon', 'GUILD', wkrelay_v1)
        handlers.WKRELAY('Relay2 Mon', 'GUILD', wkrelay_v1)
        clock = clock + 1; for _, f in ipairs(timers) do f() end
        local early = 0
        for _, p in ipairs(outgoing) do if p[1] == 'WKRELAY' then early = early + 1 end end
        assert(early == 0, 'WKRELAY must wait for jitter window before sending')
        clock = clock + 20; for _, f in ipairs(timers) do f() end
        local sent = 0
        for _, p in ipairs(outgoing) do if p[1] == 'WKRELAY' then sent = sent + 1 end end
        assert(sent == 1, 'stale WKRELAY must not suppress backup WKRELAY')

        -- 2. Single current WKRELAY keeps backup; two distinct current WKRELAYs suppress
        clock = clock + 35
        outgoing = {}
        handlers.WKQUERY('Dave Mon', 'GUILD', '')
        handlers.WKRELAY('Relay1 Mon', 'GUILD', wkrelay_v2)
        clock = clock + 20; for _, f in ipairs(timers) do f() end
        sent = 0
        for _, p in ipairs(outgoing) do if p[1] == 'WKRELAY' then sent = sent + 1 end end
        assert(sent == 1, 'single current WKRELAY must keep backup alive')

        clock = clock + 35
        outgoing = {}
        handlers.WKQUERY('Eve Mon', 'GUILD', '')
        handlers.WKRELAY('Relay1 Mon', 'GUILD', wkrelay_v2)
        handlers.WKRELAY('Relay2 Mon', 'GUILD', wkrelay_v2)
        clock = clock + 20; for _, f in ipairs(timers) do f() end
        sent = 0
        for _, p in ipairs(outgoing) do if p[1] == 'WKRELAY' then sent = sent + 1 end end
        assert(sent == 0, 'two distinct current WKRELAYs must suppress WKRELAY')

        -- 3. Direct WKPROF from owner suppresses immediately
        clock = clock + 35
        outgoing = {}
        handlers.WKQUERY('Frank Mon', 'GUILD', '')
        handlers.WKPROF('Alice Mon', 'GUILD', prof_v2)
        clock = clock + 20; for _, f in ipairs(timers) do f() end
        sent = 0
        for _, p in ipairs(outgoing) do if p[1] == 'WKRELAY' then sent = sent + 1 end end
        assert(sent == 0, 'direct WKPROF must suppress WKRELAY immediately')
    ''')


def test_workshop_orders_roster_burst_coalescing():
    mod = runpy.run_path(str(ROOT / 'tests/test_workshop_orders.py'))
    make_client = mod['client']
    tick = mod['tick']
    c = make_client('Alice')
    tick(c)
    c.execute('''
        OldKraken.WorkshopOrders:Show()
        local w = OldKrakenWorkshopOrdersFrame
        assert(w and type(w.orderForm) == 'table')
        if type(w.createForm) ~= 'table' then w.createForm = w.orderForm end
        w.createForm:Show()
        local previewCalls = 0
        local origPreview = w.orderForm.UpdateOrderCraftersPreview
        w.orderForm.UpdateOrderCraftersPreview = function(...)
            previewCalls = previewCalls + 1
            if origPreview then return origPreview(...) end
        end

        local listener
        for _, f in ipairs(frames) do
            if f.events and f.events.GUILD_ROSTER_UPDATE and f.scripts and f.scripts.OnEvent then
                listener = f
            end
        end
        assert(listener, 'WorkshopOrders GUILD_ROSTER_UPDATE listener must exist')

        local queued = {}
        local origAfter = C_Timer.After
        C_Timer.After = function(delay, fn)
            queued[#queued + 1] = { delay = delay, fn = fn }
        end

        for _ = 1, 10 do
            listener.scripts.OnEvent(listener, 'GUILD_ROSTER_UPDATE')
        end
        assert(previewCalls == 0, 'burst GUILD_ROSTER_UPDATE must defer UpdateOrderCraftersPreview')
        assert(#queued == 1, 'burst GUILD_ROSTER_UPDATE must schedule only one 0.25s timer')
        queued[1].fn()
        assert(previewCalls == 1, 'deferred timer must run UpdateOrderCraftersPreview once')

        -- Hidden window + hidden createForm must not schedule anything
        w:Hide()
        w.createForm:Hide()
        queued = {}
        listener.scripts.OnEvent(listener, 'GUILD_ROSTER_UPDATE')
        assert(#queued == 0, 'hidden WorkshopOrders must not schedule roster refresh')
        C_Timer.After = origAfter
    ''')


if __name__ == '__main__':
    test_core_perf_commands_and_metrics()
    test_comm_hex_codec_and_cache_counters()
    test_export_snapshot_meta_matches_export_snapshot()
    test_part1_filters_skip_non_target_multipart()
    test_seen_senders_guild_reset_and_version_updates()
    test_workshop_sync_suppresses_duplicate_relay_wridx()
    test_workshop_sync_multi_provider_backup_failover()
    test_group_finder_people_party_only_and_index_reuse()
    test_comm_traffic_counters_and_commands()
    test_workshop_orders_worelay_suppression()
    test_workshop_orders_woresr_third_party_suppression_and_actor_query()
    test_workshop_wkrelay_suppression()
    test_workshop_orders_roster_burst_coalescing()
    test_workshop_recipes_first_open_perf_labels()
    test_workshop_recipes_targeted_count_invalidation()
    test_workshop_recipes_render_name_cache_and_sort_keys()
    test_workshop_recipes_indexes_count_cache_and_masters_perf()
    test_workshop_recipes_ui_skips_findmasters_fallback_during_rebuild()
    test_workshop_get_all_profession_masters_equivalence()
    test_workshop_recipes_render_filter_short_circuit()
    test_workshop_recipes_masters_counts_diagnostics()
    test_workshop_recipes_profession_index_fast_path_and_guards()
    test_perf_boot_once_and_startup_spans()
    test_workshop_recipes_master_count_cache_scope_and_dirty_invalidation()
    test_workshop_recipes_index_debounce_and_roster_cache()
    test_workshop_recipes_r2_fixes()
    print('Perf diagnostics and codec/cache checks passed')
