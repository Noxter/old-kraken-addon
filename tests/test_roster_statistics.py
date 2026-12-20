from test_roster_kick import setup_env


def _setup_stats_env(lang='ukUA'):
    lua = setup_env(lang=lang)
    lua.execute('''
        UIDropDownMenu_SetText = function(f, txt)
            if f then f.text = txt end
        end
        sendCalls = {}
        commCalls = {}
        guildRosterRequests = 0
        C_GuildInfo = {
            GuildRoster = function()
                guildRosterRequests = guildRosterRequests + 1
            end,
        }
        OldKraken.Communication = {
            RegisterHandler = function() end,
            RequestRosterPresence = function() commCalls[#commCalls + 1] = 'presence' end,
            SendProtocol = function(...) commCalls[#commCalls + 1] = 'send' end,
            PruneRosterPresence = function() end,
        }
        OldKraken.GuildRosterHistory = {
            CreateEmbedded = function(_, parent)
                local f = CreateFrame('Frame', nil, parent)
                f:Hide()
                return f
            end,
            RequestLog = function() end,
            RenderUI = function() end,
        }

        perfRecords = {}
        OldKraken.perfEnabled = true
        function debugprofilestop() return 100 end
        function OldKraken:PerfRecord(key, dt, count)
            perfRecords[#perfRecords + 1] = { key = key, dt = dt, count = count }
        end

        rosterMembers = {
            { 'Alpha', 'Гільдмайстер', 0, 60, 'Воїн', 'Оргріммар', '', '', true, nil, 'WARRIOR' },
            { 'Bravo', 'Офіцер', 1, 55, 'Маг', 'Штормград', '', '', true, nil, 'MAGE' },
            { 'Charlie', 'Офіцер', 1, 45, 'Жрець', 'Каражан', '', '', false, nil, 'PRIEST' },
            { 'Delta', 'Ветеран', 2, 33, 'Розбійник', 'Терниста', '', '', true, nil, 'ROGUE' },
            { 'Echo', 'Боєць', 3, 24, 'Мисливець', 'Барренс', '', '', false, nil, 'HUNTER' },
            { 'Foxtrot', 'Боєць', 3, 15, 'Паладин', 'Елвінн', '', '', true, nil, 'PALADIN' },
            { 'Golf', 'Новачок', 4, 5, 'Друїд', 'Дарнасс', '', '', false, nil, 'DRUID' },
            { 'Hotel', 'Новачок', 4, 60, 'Воїн', 'Оргріммар', '', '', false, nil, 'WARRIOR' },
        }
    ''')
    return lua


def test_1_unloaded_partial_and_full_scan():
    lua = _setup_stats_env()
    lua.execute('''
        local R = OldKraken.GuildRoster
        -- Unloaded state before Load()
        local s0 = R:GetScanStatus()
        assert(not s0.complete and s0.loaded == 0 and s0.total == 0, 'unloaded roster must report incomplete 0/0')

        R:Show()
        local rf = OldKrakenRosterFrame
        assert(rf and rf.statsSubTab, 'statsSubTab must exist')
        rf.statsSubTab.scripts.OnClick(rf.statsSubTab)
        local sp = OldKrakenRosterStatsEmbedded
        assert(sp and sp:IsShown(), 'statsPanel must be shown')

        -- Partial scan: GetNumGuildMembers = 10, but 2 entries are nil
        rosterMembers[9] = nil
        rosterMembers[10] = nil
        function GetNumGuildMembers() return 10 end
        R:Load()
        local sPart = R:GetScanStatus()
        assert(not sPart.complete and sPart.loaded == 8 and sPart.total == 10, 'partial scan must report 8/10 incomplete')
        assert(sp.warningBanner:IsShown(), 'warning banner must be shown on partial scan')
        assert(sp.scanIndicator:IsShown(), 'scanIndicator must be shown on partial scan')
        assert(string.find(sp.scanIndicator:GetText(), 'неповний %(8/10%)'), 'scanIndicator must show incomplete 8/10')

        -- Refresh action in warning banner requests guild roster update
        local prevReq = guildRosterRequests
        sp.refreshButton.scripts.OnClick(sp.refreshButton)
        assert(guildRosterRequests == prevReq + 1, 'refresh button must call RequestUpdate')

        -- Full scan: 8/8
        function GetNumGuildMembers() return #rosterMembers end
        R:Load()
        local sFull = R:GetScanStatus()
        assert(sFull.complete and sFull.loaded == 8 and sFull.total == 8, 'full scan must report 8/8 complete')
        assert(not sp.warningBanner:IsShown(), 'warning banner must hide on full scan')
        assert(not sp.scanIndicator:IsShown(), 'scanIndicator must hide on full scan')
    ''')


def test_2_aggregation_classes_levels_ranks_and_scope():
    lua = _setup_stats_env()
    lua.execute('''
        local R = OldKraken.GuildRoster
        R:Load()
        local allStats = R:GetStatistics('all')
        assert(allStats.total == 8, 'all scope total must be 8')
        assert(#allStats.classes == 9, 'must include all 9 classes including zeros')
        assert(#allStats.levels == 7, 'must include all 7 level buckets')
        assert(#allStats.ranks == 5, 'must include all 5 guild ranks')

        local byClass = {}
        for _, c in ipairs(allStats.classes) do byClass[c.token] = c end
        assert(byClass.WARRIOR.count == 2 and byClass.WARRIOR.percent == 25)
        assert(byClass.SHAMAN.count == 0 and byClass.SHAMAN.percent == 0 and byClass.SHAMAN.ratio == 0)
        assert(byClass.WARRIOR.ratio == 1, 'max class must have ratio 1')

        local byLevel = {}
        for _, l in ipairs(allStats.levels) do byLevel[l.key] = l end
        assert(byLevel['60'].count == 2 and byLevel['60'].percent == 25)
        assert(byLevel['50-59'].count == 1)
        assert(byLevel['40-49'].count == 1)
        assert(byLevel['30-39'].count == 1)
        assert(byLevel['20-29'].count == 1)
        assert(byLevel['10-19'].count == 1)
        assert(byLevel['1-9'].count == 1)

        -- Online scope: Alpha(60,WARRIOR,r0), Bravo(55,MAGE,r1), Delta(33,ROGUE,r2), Foxtrot(15,PALADIN,r3) -> 4 members
        local onlineStats = R:GetStatistics('online')
        assert(onlineStats.total == 4, 'online scope total must be 4')
        local onClass = {}
        for _, c in ipairs(onlineStats.classes) do onClass[c.token] = c end
        assert(onClass.WARRIOR.count == 1 and onClass.WARRIOR.percent == 25)
        assert(onClass.DRUID.count == 0 and onClass.DRUID.percent == 0)
        assert(onlineStats.ranks[5].count == 0, 'rank with 0 online must remain visible with count 0')
    ''')


def test_3_drilldown_navigation_back_reset_and_no_persistence():
    lua = _setup_stats_env()
    lua.execute('''
        local R = OldKraken.GuildRoster
        -- Set persisted settings to non-default values to prove drilldown does not mutate them
        OldKraken.DB.settings.roster.status = 'offline'
        OldKraken.DB.settings.roster.class = 'DRUID'
        local origDbKeys = {}
        for k, _ in pairs(OldKraken.DB) do origDbKeys[k] = true end

        R:Load()
        R:Show()
        local rf = OldKrakenRosterFrame
        rf.statsSubTab.scripts.OnClick(rf.statsSubTab)
        local sp = OldKrakenRosterStatsEmbedded

        -- Toggle scope to "Тільки онлайн"
        sp.scopeOnlineChip.scripts.OnClick(sp.scopeOnlineChip)
        assert(sp.lastStats.scope == 'online' and sp.lastStats.total == 4)

        -- Click WARRIOR class row (index 9 in CLASS_ORDER)
        local warriorRow
        for _, row in ipairs(sp.classCard.rows) do
            if row.itemData and row.itemData.token == 'WARRIOR' then
                warriorRow = row
                break
            end
        end
        assert(warriorRow ~= nil, 'WARRIOR row must exist')
        warriorRow.scripts.OnClick(warriorRow)

        assert(not sp:IsShown(), 'clicking stat row must switch to list tab and hide statsPanel')
        assert(rf.backToStatsButton:IsShown(), 'backToStatsButton must be shown during drilldown')
        assert(string.find(rf.summaryText:GetText(), 'Статистика:'), 'summary must indicate active stats filter')

        -- Only Alpha (WARRIOR, online) should match, NOT Hotel (WARRIOR, offline)
        local tsv = R:BuildExportTSV()
        assert(string.find(tsv, 'Alpha') and not string.find(tsv, 'Hotel'), 'drilldown must sync online scope')

        -- Persisted DB settings must be untouched
        assert(OldKraken.DB.settings.roster.status == 'offline', 'persisted status must not be mutated')
        assert(OldKraken.DB.settings.roster.class == 'DRUID', 'persisted class must not be mutated')
        for k, _ in pairs(OldKraken.DB) do
            assert(origDbKeys[k], 'no new SavedVariables top-level keys allowed')
        end

        -- Back to Statistics button returns to stats tab
        rf.backToStatsButton.scripts.OnClick(rf.backToStatsButton)
        assert(sp:IsShown(), 'backToStatsButton must return to statsPanel')

        -- Level bucket drilldown (10-19 -> Foxtrot)
        sp.levelCard.rows[6].scripts.OnClick(sp.levelCard.rows[6])
        local tsvLvl = R:BuildExportTSV()
        assert(string.find(tsvLvl, 'Foxtrot') and not string.find(tsvLvl, 'Alpha'), 'level drilldown 10-19 must match Foxtrot')

        -- Reset clears transient drilldown completely
        rf.resetButton.scripts.OnClick(rf.resetButton)
        assert(not rf.backToStatsButton:IsShown(), 'reset must clear drilldown and hide backToStatsButton')
        assert(OldKraken.DB.settings.roster.status == 'all' and OldKraken.DB.settings.roster.class == 'ALL')
        local tsvAll = R:BuildExportTSV()
        assert(string.find(tsvAll, 'Alpha') and string.find(tsvAll, 'Hotel'), 'reset must restore all members')
    ''')


def test_4_lazy_aggregation_and_zero_comm_side_effects():
    lua = _setup_stats_env()
    lua.execute('''
        local R = OldKraken.GuildRoster
        R:Load()
        R:Show()
        local rf = OldKrakenRosterFrame
        local function countStatsPerf()
            local n = 0
            for _, rec in ipairs(perfRecords) do
                if rec.key == 'roster.stats' then n = n + 1 end
            end
            return n
        end

        -- While on list tab, Load/Render must NOT compute stats
        perfRecords = {}
        commCalls = {}
        R:Load()
        R:Render()
        assert(countStatsPerf() == 0, 'stats must not be computed when stats tab is hidden')

        -- Opening stats tab triggers lazy computation
        rf.statsSubTab.scripts.OnClick(rf.statsSubTab)
        assert(countStatsPerf() == 1, 'opening stats tab must compute stats once')

        -- Updating roster while stats tab is visible recomputes stats
        R:Load()
        assert(countStatsPerf() == 2, 'Load while stats tab visible must update stats')

        -- Switching scope recomputes, still 0 comm calls
        local sp = OldKrakenRosterStatsEmbedded
        sp.scopeOnlineChip.scripts.OnClick(sp.scopeOnlineChip)
        assert(#commCalls == 0, 'statistics must produce zero communication calls')
    ''')


def test_5_english_locale():
    lua = _setup_stats_env(lang='enUS')
    lua.execute('''
        local R = OldKraken.GuildRoster
        R:Load()
        R:Show()
        local rf = OldKrakenRosterFrame
        rf.statsSubTab.scripts.OnClick(rf.statsSubTab)
        local sp = OldKrakenRosterStatsEmbedded
        assert(sp.liveCaption == nil, 'technical live aggregation caption must not exist')
        assert(not sp.scanIndicator:IsShown(), 'complete scan indicator must be hidden')
    ''')


def test_6_manual_filter_overrides_clear_drilldown():
    lua = _setup_stats_env()
    lua.execute('''
        local R = OldKraken.GuildRoster
        local lastOnlineByName = { Charlie = { 0, 2, 0, 0 } }
        function GetGuildRosterLastOnline(idx)
            local m = rosterMembers[idx]
            local lo = m and lastOnlineByName[m[1]]
            if lo then return lo[1], lo[2], lo[3], lo[4] end
            return nil
        end

        R:Load()
        R:Show()
        local rf = OldKrakenRosterFrame

        local function selectDropdown(dropdown, targetValue)
            dropdownItems = {}
            assert(dropdown and dropdown._init, 'dropdown must have _init')
            dropdown._init(dropdown, 1)
            for _, item in ipairs(dropdownItems) do
                if item.value == targetValue then
                    item.func()
                    return
                end
            end
            error('dropdown value not found: ' .. tostring(targetValue))
        end

        local function drillWarriorOnline()
            OldKraken.DB.settings.roster.status = 'all'
            OldKraken.DB.settings.roster.class = 'ALL'
            rf.statsSubTab.scripts.OnClick(rf.statsSubTab)
            local sp = OldKrakenRosterStatsEmbedded
            sp.scopeOnlineChip.scripts.OnClick(sp.scopeOnlineChip)
            for _, row in ipairs(sp.classCard.rows) do
                if row.itemData and row.itemData.token == 'WARRIOR' then
                    row.scripts.OnClick(row)
                    break
                end
            end
            assert(rf.backToStatsButton:IsShown(), 'drilldown must be active')
            assert(string.find(rf.summaryText:GetText(), 'Статистика:'), 'summary must show drilldown')
        end

        -- 1. Status dropdown clears drilldown and applies new status without mutating class
        drillWarriorOnline()
        selectDropdown(rf.statusDropdown, 'offline')
        assert(not rf.backToStatsButton:IsShown(), 'status change must hide backToStatsButton')
        assert(not string.find(rf.summaryText:GetText(), 'Статистика:'), 'summary must clear stats label')
        assert(string.find(rf.statusDropdown.text or '', 'офлайн'), 'status dropdown label must update')
        assert(OldKraken.DB.settings.roster.status == 'offline' and OldKraken.DB.settings.roster.class == 'ALL')
        local tsvStatus = R:BuildExportTSV()
        assert(string.find(tsvStatus, 'Charlie') and string.find(tsvStatus, 'Hotel') and not string.find(tsvStatus, 'Alpha'), 'offline filter must apply')
        rf.resetButton.scripts.OnClick(rf.resetButton)

        -- 2. Class dropdown clears drilldown and applies new class without mutating status
        drillWarriorOnline()
        OldKraken.DB.settings.roster.status = 'online'
        selectDropdown(rf.classDropdown, 'MAGE')
        assert(not rf.backToStatsButton:IsShown(), 'class change must hide backToStatsButton')
        assert(not string.find(rf.summaryText:GetText(), 'Статистика:'), 'summary must clear stats label')
        assert(string.find(rf.classDropdown.text or '', 'Клас: ') and not string.find(rf.classDropdown.text or '', 'усі'), 'class dropdown label must update')
        assert(OldKraken.DB.settings.roster.class == 'MAGE' and OldKraken.DB.settings.roster.status == 'online')
        local tsvClass = R:BuildExportTSV()
        assert(string.find(tsvClass, 'Bravo') and not string.find(tsvClass, 'Alpha'), 'MAGE filter must apply')
        rf.resetButton.scripts.OnClick(rf.resetButton)

        -- 3. Rank dropdown clears drilldown and applies rank without mutating status/class
        drillWarriorOnline()
        selectDropdown(rf.rankDropdown, 'i:1')
        assert(not rf.backToStatsButton:IsShown(), 'rank change must hide backToStatsButton')
        assert(not string.find(rf.summaryText:GetText(), 'Статистика:'), 'summary must clear stats label')
        assert(string.find(rf.rankDropdown.text or '', 'Офіцер'), 'rank dropdown label must update')
        assert(OldKraken.DB.settings.roster.status == 'all' and OldKraken.DB.settings.roster.class == 'ALL')
        local tsvRank = R:BuildExportTSV()
        assert(string.find(tsvRank, 'Bravo') and string.find(tsvRank, 'Charlie') and not string.find(tsvRank, 'Alpha'), 'rank filter must apply')
        rf.resetButton.scripts.OnClick(rf.resetButton)

        -- 4a. Min level box clears drilldown and applies min level
        drillWarriorOnline()
        rf.minLevelBox:SetText('50')
        rf.minLevelBox.scripts.OnTextChanged(rf.minLevelBox)
        assert(not rf.backToStatsButton:IsShown(), 'minLevel change must hide backToStatsButton')
        assert(not string.find(rf.summaryText:GetText(), 'Статистика:'), 'summary must clear stats label')
        assert(OldKraken.DB.settings.roster.status == 'all' and OldKraken.DB.settings.roster.class == 'ALL')
        local tsvMin = R:BuildExportTSV()
        assert(string.find(tsvMin, 'Bravo') and not string.find(tsvMin, 'Delta'), 'minLevel 50 must include Bravo and exclude Delta')
        rf.resetButton.scripts.OnClick(rf.resetButton)

        -- 4b. Max level box clears drilldown and applies max level
        drillWarriorOnline()
        rf.maxLevelBox:SetText('10')
        rf.maxLevelBox.scripts.OnTextChanged(rf.maxLevelBox)
        assert(not rf.backToStatsButton:IsShown(), 'maxLevel change must hide backToStatsButton')
        assert(not string.find(rf.summaryText:GetText(), 'Статистика:'), 'summary must clear stats label')
        assert(OldKraken.DB.settings.roster.status == 'all' and OldKraken.DB.settings.roster.class == 'ALL')
        local tsvMax = R:BuildExportTSV()
        assert(string.find(tsvMax, 'Golf') and not string.find(tsvMax, 'Alpha'), 'maxLevel 10 must include Golf and exclude Alpha')
        rf.resetButton.scripts.OnClick(rf.resetButton)

        -- 5. Addon filter clears drilldown and applies addon filter without mutating status/class
        drillWarriorOnline()
        selectDropdown(rf.addonFilter, 'yes')
        assert(not rf.backToStatsButton:IsShown(), 'addonFilter change must hide backToStatsButton')
        assert(not string.find(rf.summaryText:GetText(), 'Статистика:'), 'summary must clear stats label')
        assert(string.find(rf.summaryText:GetText(), 'аддон: є'), 'summary must show addon filter')
        assert(OldKraken.DB.settings.roster.status == 'all' and OldKraken.DB.settings.roster.class == 'ALL')
        local tsvAddon = R:BuildExportTSV()
        assert(not string.find(tsvAddon, 'Alpha'), 'addon=yes with no presence must exclude Alpha')
        rf.resetButton.scripts.OnClick(rf.resetButton)

        -- 6. Inactivity filter clears drilldown and applies inactivity filter
        drillWarriorOnline()
        selectDropdown(rf.inactivityDropdown, '30')
        assert(not rf.backToStatsButton:IsShown(), 'inactivity change must hide backToStatsButton')
        assert(not string.find(rf.summaryText:GetText(), 'Статистика:'), 'summary must clear stats label')
        assert(string.find(rf.inactivityDropdown.text or '', '30'), 'inactivity dropdown label must update')
        assert(OldKraken.DB.settings.roster.status == 'all' and OldKraken.DB.settings.roster.class == 'ALL')
        local tsvInact = R:BuildExportTSV()
        assert(string.find(tsvInact, 'Charlie') and not string.find(tsvInact, 'Alpha'), 'inactivity 30d must match Charlie')
        rf.resetButton.scripts.OnClick(rf.resetButton)

        -- 7a. Sort dropdown clears drilldown and updates sort
        drillWarriorOnline()
        selectDropdown(rf.sortDropdown, 'lastOnlineDesc')
        assert(not rf.backToStatsButton:IsShown(), 'sort dropdown must hide backToStatsButton')
        assert(not string.find(rf.summaryText:GetText(), 'Статистика:'), 'summary must clear stats label')
        assert(OldKraken.DB.settings.roster.sort == 'lastOnline' and OldKraken.DB.settings.roster.ascending == false)
        assert(OldKraken.DB.settings.roster.status == 'all' and OldKraken.DB.settings.roster.class == 'ALL')
        local tsvSortDrop = R:BuildExportTSV()
        assert(string.find(tsvSortDrop, 'Bravo') and string.find(tsvSortDrop, 'Charlie'), 'clearing drilldown on sort must show all members')
        rf.resetButton.scripts.OnClick(rf.resetButton)

        -- 7b. Column header sort clears drilldown and updates sort
        drillWarriorOnline()
        local nameHeader
        for _, f in ipairs(frames) do
            if f.sortKey == 'name' then nameHeader = f; break end
        end
        assert(nameHeader and nameHeader.scripts.OnClick, 'name column header must exist')
        nameHeader.scripts.OnClick(nameHeader)
        assert(not rf.backToStatsButton:IsShown(), 'column sort must hide backToStatsButton')
        assert(not string.find(rf.summaryText:GetText(), 'Статистика:'), 'summary must clear stats label')
        assert(OldKraken.DB.settings.roster.sort == 'name' and OldKraken.DB.settings.roster.ascending == true)
        assert(OldKraken.DB.settings.roster.status == 'all' and OldKraken.DB.settings.roster.class == 'ALL')
        local tsvSortCol = R:BuildExportTSV()
        assert(string.find(tsvSortCol, 'Bravo') and string.find(tsvSortCol, 'Golf'), 'clearing drilldown on column sort must show all members')
    ''')


if __name__ == '__main__':
    test_1_unloaded_partial_and_full_scan()
    test_2_aggregation_classes_levels_ranks_and_scope()
    test_3_drilldown_navigation_back_reset_and_no_persistence()
    test_4_lazy_aggregation_and_zero_comm_side_effects()
    test_5_english_locale()
    test_6_manual_filter_overrides_clear_drilldown()
    print('Roster statistics checks passed')
