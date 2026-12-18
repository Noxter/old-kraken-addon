from test_roster_kick import setup_env


def _setup_stats_env(lang='ukUA'):
    lua = setup_env(lang=lang)
    lua.execute('''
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
        assert(string.find(sp.scanIndicator:GetText(), 'повний %(8/8%)'), 'scanIndicator must show complete 8/8')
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
        assert(sp.liveCaption:GetText() == 'Live aggregation · 0 network traffic')
        assert(string.find(sp.scanIndicator:GetText(), 'Scan: complete %(8/8%)'))
    ''')


if __name__ == '__main__':
    test_1_unloaded_partial_and_full_scan()
    test_2_aggregation_classes_levels_ranks_and_scope()
    test_3_drilldown_navigation_back_reset_and_no_persistence()
    test_4_lazy_aggregation_and_zero_comm_side_effects()
    test_5_english_locale()
    print('Roster statistics checks passed')
