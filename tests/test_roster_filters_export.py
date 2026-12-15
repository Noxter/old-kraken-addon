from test_roster_kick import setup_env


def _setup_extended_roster(lang='ukUA'):
    lua = setup_env(lang=lang)
    lua.execute("""
        canViewOfficer = false
        function CanViewOfficerNote() return canViewOfficer end

        rosterMembers = {
            {'Noxter Moon', 'Гільдмайстер', 0, 60, 'Воїн', 'Оргріммар', 'Мейн танк\tРЛ', 'Офіцер 1', true, nil, 'WARRIOR'},
            {'Noxter Alt', 'Твінк', 2, 35, 'Маг', 'Штормград', 'Крафтер алхімія', 'Секрет 2', false, nil, 'MAGE'},
            {'Veles Sun', 'Офіцер', 1, 60, 'Жрець', 'Каражан', 'Хіл статик', 'Офіцер 3', true, nil, 'PRIEST'},
            {'Bohdan Star', 'Новачок', 5, 19, 'Мисливець', 'Барренс', 'Квести', 'Секрет 4', false, nil, 'HUNTER'},
        }
        function GetGuildRosterLastOnline(idx)
            if idx == 2 then return 0, 0, 2, 5 end
            if idx == 4 then return 0, 1, 0, 0 end
            return 0, 0, 0, 0
        end

        -- Link Noxter Moon (main) and Noxter Alt (alt) in GuildRosterAlts
        OldKraken.GuildRosterAlts = {
            GetMemberGroup = function(_, memberName)
                if memberName == 'Noxter Moon' or memberName == 'Noxter Alt' then
                    return { main = 'Noxter Moon', members = { 'Noxter Moon', 'Noxter Alt' } }
                end
                return nil
            end,
        }

        OldKraken.GuildRoster:Load()
        OldKraken.GuildRoster:Show()
    """)
    return lua


def test_extended_search_and_filters():
    lua = _setup_extended_roster('ukUA')
    lua.execute("""
        local R = OldKraken.GuildRoster
        local frame = OldKrakenRosterFrame
        assert(frame ~= nil and frame.rankDropdown ~= nil)
        assert(frame.minLevelBox ~= nil and frame.maxLevelBox ~= nil and frame.exportButton ~= nil)
        assert(frame.filtersCatcher ~= nil, 'outside-click catcher must be exposed for regression checks')
        assert(frame.filtersCatcher.parent == (UIParent or frame), 'outside-click catcher must cover UIParent, not only the roster')
        frame.filtersPopover:Show()
        assert(frame.filtersCatcher.shown, 'showing the popover must show the outside-click catcher')
        frame.filtersCatcher.scripts.OnClick(frame.filtersCatcher)
        assert(not frame.filtersPopover.shown and not frame.filtersCatcher.shown, 'outside click must close the popover')

        local function visibleNames()
            local tsv = R:BuildExportTSV()
            local names = {}
            local first = true
            for line in string.gmatch(tsv .. '\\n', '([^\\n]*)\\n') do
                if line ~= '' then
                    if first then
                        first = false
                    else
                        local name = string.match(line, '^([^\\t]+)')
                        if name then table.insert(names, name) end
                    end
                end
            end
            return names
        end

        -- 1) Cyrillic case-insensitive search across zone, rank, publicNote (and NOT officerNote)
        frame.searchBox:SetText('алхімія')
        frame.searchBox.scripts.OnTextChanged(frame.searchBox)
        local n1 = visibleNames()
        assert(#n1 == 1 and n1[1] == 'Noxter Alt', 'search must match publicNote in Cyrillic case-insensitively')

        frame.searchBox:SetText('каражан')
        frame.searchBox.scripts.OnTextChanged(frame.searchBox)
        local n2 = visibleNames()
        assert(#n2 == 1 and n2[1] == 'Veles Sun', 'search must match zone in Cyrillic')

        frame.searchBox:SetText('офіцер 3')
        frame.searchBox.scripts.OnTextChanged(frame.searchBox)
        local nSec = visibleNames()
        assert(#nSec == 0, 'search must not match officerNote')

        frame.searchBox:SetText('')
        frame.searchBox.scripts.OnTextChanged(frame.searchBox)

        -- 2) Level range filter
        frame.minLevelBox:SetText('20')
        frame.minLevelBox.scripts.OnTextChanged(frame.minLevelBox)
        frame.maxLevelBox:SetText('59')
        frame.maxLevelBox.scripts.OnTextChanged(frame.maxLevelBox)
        local nLvl = visibleNames()
        assert(#nLvl == 1 and nLvl[1] == 'Noxter Alt', 'level range 20..59 must match only level 35')

        -- 3) Reset clears all filters including level bounds
        frame.resetButton.scripts.OnClick(frame.resetButton)
        assert(frame.minLevelBox:GetText() == '' and frame.maxLevelBox:GetText() == '')
        assert(#visibleNames() == 4, 'reset must restore all 4 members')

        -- 4) Rank filter via dropdown
        local pickedRank
        local origAdd = UIDropDownMenu_AddButton
        UIDropDownMenu_AddButton = function(info)
            if info.value == 'i:1' then pickedRank = info end
        end
        frame.rankDropdown._init(frame.rankDropdown, 1)
        UIDropDownMenu_AddButton = origAdd
        assert(pickedRank ~= nil, 'rank dropdown must list rank index 1')
        pickedRank.func()
        local nRank = visibleNames()
        assert(#nRank == 1 and nRank[1] == 'Veles Sun', 'rank filter must match rank index 1')
        frame.resetButton.scripts.OnClick(frame.resetButton)
    """)


def test_tsv_export_and_officer_note_gate():
    lua = _setup_extended_roster('enUS')
    lua.execute("""
        local R = OldKraken.GuildRoster
        local frame = OldKrakenRosterFrame

        -- Filter to level 60..60
        frame.minLevelBox:SetText('60')
        frame.minLevelBox.scripts.OnTextChanged(frame.minLevelBox)

        -- Without CanViewOfficerNote(), officer notes must be omitted
        local tsvNoOff = R:BuildExportTSV()
        assert(string.find(tsvNoOff, 'Officer note', 1, true) == nil, 'officer note header must be hidden without permission')
        assert(string.find(tsvNoOff, 'Офіцер 1', 1, true) == nil, 'officer note value must be hidden without permission')
        assert(string.find(tsvNoOff, 'Мейн танк РЛ', 1, true) ~= nil, 'tab inside publicNote must be sanitized to space')
        assert(string.find(tsvNoOff, 'Noxter Moon\tMain\tNoxter Moon', 1, true) ~= nil, 'Main/Alt columns must be exported')
        assert(string.find(tsvNoOff, 'Bohdan Star', 1, true) == nil, 'filtered-out members must not be exported')

        -- With CanViewOfficerNote() == true, officerNote is loaded and exported
        canViewOfficer = true
        R:Load()
        local tsvOff = R:BuildExportTSV()
        assert(string.find(tsvOff, 'Officer note', 1, true) ~= nil, 'officer note header must appear with permission')
        assert(string.find(tsvOff, 'Офіцер 1', 1, true) ~= nil, 'officer note value must appear with permission')

        -- Spreadsheet formula-like values must be exported as text.
        local savedAlts = OldKraken.GuildRosterAlts
        OldKraken.GuildRosterAlts = nil
        local formulaTsv = R:BuildExportTSV({
            {
                name = '=HYPERLINK("https://example.invalid","click")',
                rank = '+SUM(1,1)',
                level = 60,
                classFile = 'MAGE',
                zone = ' @SUM(1,1)',
                publicNote = '-1+1',
                officerNote = '=2+2',
                isOnline = true,
            },
        })
        OldKraken.GuildRosterAlts = savedAlts
        assert(string.find(formulaTsv, "'=HYPERLINK", 1, true) ~= nil, 'formula-like names must be forced to text')
        assert(string.find(formulaTsv, "\t'+SUM", 1, true) ~= nil, 'formula-like ranks must be forced to text')
        assert(string.find(formulaTsv, "\t' @SUM", 1, true) ~= nil, 'formula-like values after whitespace must be forced to text')
        assert(string.find(formulaTsv, "\t'-1+1", 1, true) ~= nil, 'formula-like public notes must be forced to text')
        assert(string.find(formulaTsv, "\t'=2+2", 1, true) ~= nil, 'formula-like officer notes must be forced to text')

        -- Export button opens copy dialog with TSV
        frame.exportButton.scripts.OnClick(frame.exportButton)
        assert(OldKrakenRosterExportFrame ~= nil and OldKrakenRosterExportFrame:IsShown())
        assert(OldKrakenRosterExportFrame.edit:GetText() == tsvOff)
    """)


def test_inactivity_filter_and_last_online_sort():
    lua = setup_env(lang='ukUA')
    lua.execute("""
        rosterMembers = {
            {'OnlineGuy', 'Офіцер', 1, 60, 'Жрець', 'Каражан', '', '', true, nil, 'PRIEST'},
            {'RecentOff', 'Учасник', 2, 60, 'Воїн', 'Оргріммар', '', '', false, nil, 'WARRIOR'},
            {'Old35Days', 'Учасник', 2, 60, 'Маг', 'Штормград', '', '', false, nil, 'MAGE'},
            {'Old95Days', 'Новачок', 4, 40, 'Мисливець', 'Барренс', '', '', false, nil, 'HUNTER'},
            {'Old1Year', 'Новачок', 4, 25, 'Друїд', 'Танаріс', '', '', false, nil, 'DRUID'},
            {'UnknownOff', 'Новачок', 4, 15, 'Розбійник', 'Дуротар', '', '', false, nil, 'ROGUE'},
        }
        function GetGuildRosterLastOnline(idx)
            if idx == 2 then return 0, 0, 10, 0 end
            if idx == 3 then return 0, 1, 5, 0 end
            if idx == 4 then return 0, 3, 5, 0 end
            if idx == 5 then return 1, 0, 2, 0 end
            return nil
        end

        OldKraken.GuildRoster:Load()
        OldKraken.GuildRoster:Show()

        local R = OldKraken.GuildRoster
        local frame = OldKrakenRosterFrame
        assert(frame.inactivityDropdown ~= nil and frame.sortDropdown ~= nil)

        local function visibleNames()
            local tsv = R:BuildExportTSV()
            local names = {}
            local first = true
            for line in string.gmatch(tsv .. '\\n', '([^\\n]*)\\n') do
                if line ~= '' then
                    if first then
                        first = false
                    else
                        local name = string.match(line, '^([^\\t]+)')
                        if name then table.insert(names, name) end
                    end
                end
            end
            return names
        end

        -- 1) Sort by lastOnline (oldest first): online first, then oldest offline, then nil offline at the bottom
        local pickedSort
        local origAdd = UIDropDownMenu_AddButton
        UIDropDownMenu_AddButton = function(info)
            if info.value == 'lastOnlineDesc' then pickedSort = info end
        end
        frame.sortDropdown._init(frame.sortDropdown, 1)
        UIDropDownMenu_AddButton = origAdd
        assert(pickedSort ~= nil, 'sort dropdown must expose lastOnlineDesc')
        pickedSort.func()
        local sorted = visibleNames()
        assert(#sorted == 6)
        assert(sorted[1] == 'OnlineGuy', 'online member must stay first')
        assert(sorted[2] == 'Old1Year' and sorted[3] == 'Old95Days' and sorted[4] == 'Old35Days' and sorted[5] == 'RecentOff',
            'offline members with data must sort oldest first')
        assert(sorted[6] == 'UnknownOff', 'offline members without lastOnline must be separated at the bottom')

        -- 2) Inactivity filter > 90 days excludes online, < 90 days, and nil
        local function pickInactivity(val)
            local picked
            local orig = UIDropDownMenu_AddButton
            UIDropDownMenu_AddButton = function(info)
                if info.value == val then picked = info end
            end
            frame.inactivityDropdown._init(frame.inactivityDropdown, 1)
            UIDropDownMenu_AddButton = orig
            assert(picked ~= nil, 'inactivity dropdown must expose ' .. tostring(val))
            picked.func()
        end

        pickInactivity('30')
        local over30 = visibleNames()
        assert(#over30 == 3 and over30[1] == 'Old1Year' and over30[2] == 'Old95Days' and over30[3] == 'Old35Days',
            'over 30 days filter must match >= 1 month or >= 30 days offline')

        pickInactivity('60')
        local over60 = visibleNames()
        assert(#over60 == 2 and over60[1] == 'Old1Year' and over60[2] == 'Old95Days',
            'over 60 days filter must match >= 2 months offline')

        pickInactivity('90')
        local over90 = visibleNames()
        assert(#over90 == 2 and over90[1] == 'Old1Year' and over90[2] == 'Old95Days',
            'over 90 days filter must match only >= 3 months offline')

        pickInactivity('180')
        local over180 = visibleNames()
        assert(#over180 == 1 and over180[1] == 'Old1Year',
            'over 180 days filter must match only >= 6 months offline')

        -- 3) Reset restores all members, then check newest-first lastOnline sort
        frame.resetButton.scripts.OnClick(frame.resetButton)
        assert(#visibleNames() == 6, 'reset must clear inactivity filter')

        local pickedAsc
        local origAsc = UIDropDownMenu_AddButton
        UIDropDownMenu_AddButton = function(info)
            if info.value == 'lastOnlineAsc' then pickedAsc = info end
        end
        frame.sortDropdown._init(frame.sortDropdown, 1)
        UIDropDownMenu_AddButton = origAsc
        assert(pickedAsc ~= nil, 'sort dropdown must expose lastOnlineAsc')
        pickedAsc.func()
        local ascSorted = visibleNames()
        assert(ascSorted[1] == 'OnlineGuy', 'online member must stay first in newest-first sort')
        assert(ascSorted[2] == 'RecentOff' and ascSorted[3] == 'Old35Days' and ascSorted[4] == 'Old95Days' and ascSorted[5] == 'Old1Year',
            'offline members with data must sort newest first')
        assert(ascSorted[6] == 'UnknownOff', 'offline members without lastOnline must stay at the bottom')
    """)


if __name__ == '__main__':
    test_extended_search_and_filters()
    test_tsv_export_and_officer_note_gate()
    test_inactivity_filter_and_last_online_sort()
    print('Roster extended filters and TSV export checks passed')
