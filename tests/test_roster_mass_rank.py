from test_roster_kick import setup_env
from test_roster_rank_change import configure_rank_api


def setup_mass_rank_env(lang='ukUA'):
    lua = setup_env(lang=lang)
    configure_rank_api(lua)
    lua.execute('''
        OldKraken.GuildRosterHistory = {
            CreateEmbedded = function(_, parent)
                local f = CreateFrame('Frame', nil, parent)
                f:Hide()
                return f
            end,
            RequestLog = function() end,
            RenderUI = function() end,
        }
        timers = {}
        C_Timer = {
            After = function(delay, fn)
                timers[#timers + 1] = { delay = delay, fn = fn }
            end,
        }
        function runNextTimer()
            assert(#timers > 0, 'expected scheduled timer')
            local t = table.remove(timers, 1)
            t.fn()
        end
        function openMassRankPanel()
            local R = OldKraken.GuildRoster
            R:Show()
            local rf = OldKrakenRosterFrame
            assert(rf and rf.massRankSubTab, 'massRankSubTab must exist')
            rf.massRankSubTab.scripts.OnClick(rf.massRankSubTab)
            local p = OldKrakenRosterMassRankEmbedded
            assert(p and p:IsShown(), 'massRankPanel must be shown')
            -- Patch CheckButton SetChecked/GetChecked if needed on rows
            for _, row in ipairs(p.rows) do
                if not row.checkBtn._patched then
                    row.checkBtn._patched = true
                    row.checkBtn._checked = false
                    function row.checkBtn:SetChecked(v) self._checked = v == true end
                    function row.checkBtn:GetChecked() return self._checked == true end
                end
            end
            return p
        end
        function selectTargetRank(p, targetRank)
            ToggleDropDownMenu(1, nil, p.targetDropdown)
            for _, item in ipairs(dropdownItems) do
                if item.value == targetRank then
                    item.func()
                    return
                end
            end
            error('target rank not found in dropdown: ' .. tostring(targetRank))
        end
    ''')
    return lua


def test_1_wave_byte_packing_and_multibyte_names():
    lua = setup_mass_rank_env()
    lua.execute('''
        -- Build members whose /gpromote commands test exact 255B boundary, 256B overflow (+1 byte),
        -- and multibyte UTF-8 Cyrillic names.
        rosterMembers = {
            { 'Self Player', 'GM', 0, 60, 'Паладин', 'Stormwind', '', '', true, nil, 'PALADIN' },
        }
        -- '/gpromote ' = 10 bytes.
        -- 10 + 110 = 120 bytes per line. Two lines = 120 + 1 + 120 = 241 bytes.
        -- Third line of 13 bytes ('/gpromote ' + 3 chars = 13): 241 + 1 + 13 = 255 bytes (exact!)
        -- Fourth line would exceed 255.
        local nameA = 'A' .. string.rep('a', 109) -- 110 bytes -> line 120B
        local nameB = 'B' .. string.rep('b', 109) -- 110 bytes -> line 120B
        local nameC = 'Ccc' -- 3 bytes -> line 13B -> 120+1+120+1+13 = 255B exact
        local nameD = 'Dddd' -- 4 bytes -> line 14B -> would be 256B if packed with A+B
        -- Also add a Cyrillic multibyte name: 10 Cyrillic chars = 20 UTF-8 bytes -> line = 30 bytes
        local nameCyr = 'ЇжакВоїнТв' -- 20 bytes in UTF-8
        table.insert(rosterMembers, { nameA, 'Initiate', 7, 60, 'Маг', 'SW', '', '', true, nil, 'MAGE' })
        table.insert(rosterMembers, { nameB, 'Initiate', 7, 60, 'Маг', 'SW', '', '', true, nil, 'MAGE' })
        table.insert(rosterMembers, { nameC, 'Initiate', 7, 60, 'Маг', 'SW', '', '', true, nil, 'MAGE' })
        table.insert(rosterMembers, { nameD, 'Initiate', 7, 60, 'Маг', 'SW', '', '', true, nil, 'MAGE' })
        table.insert(rosterMembers, { nameCyr, 'Initiate', 7, 60, 'Маг', 'SW', '', '', true, nil, 'MAGE' })

        local p = openMassRankPanel()
        selectTargetRank(p, 6)
        p.selectVisibleButton.scripts.OnClick(p.selectVisibleButton)

        -- Wave 1: A, B, C = exact 255 bytes!
        clickSecureButton(p.executeButton)
        assert(#macroExecutions == 1)
        local m1 = macroExecutions[1]
        assert(#m1 == 255, 'expected exact 255-byte macro, got ' .. #m1)
        assert(m1 == ('/gpromote ' .. nameA .. '\\n/gpromote ' .. nameB .. '\\n/gpromote ' .. nameC))
        applyLastRankMacro()
        OldKraken.GuildRoster:Load()

        -- Wave 2: D and Cyrillic name (must not exceed 255B)
        clickSecureButton(p.executeButton)
        assert(#macroExecutions == 2)
        local m2 = macroExecutions[2]
        assert(#m2 <= 255, 'macro must never exceed 255 bytes, got ' .. #m2)
        assert(m2 == ('/gpromote ' .. nameD .. '\\n/gpromote ' .. nameCyr))
        applyLastRankMacro()
        OldKraken.GuildRoster:Load()

        -- Test +1 byte overflow (256B) is split:
        -- Replace with two 117-byte names: line = 127B each, 127 + 1 + 127 = 255B;
        -- make second 118-byte -> line = 128B -> 127 + 1 + 128 = 256B -> must split into 2 waves!
        p.resetButton = nil
        for _, child in ipairs(frames) do
            if child.parent == p and child.text == 'Скинути' then p.resetButton = child end
        end
        assert(p.resetButton)
        p.resetButton.scripts.OnClick(p.resetButton)
        rosterMembers = {
            { 'Self Player', 'GM', 0, 60, 'Паладин', 'Stormwind', '', '', true, nil, 'PALADIN' },
            { 'A' .. string.rep('x', 116), 'Initiate', 7, 60, 'Маг', 'SW', '', '', true, nil, 'MAGE' },
            { 'B' .. string.rep('y', 117), 'Initiate', 7, 60, 'Маг', 'SW', '', '', true, nil, 'MAGE' },
        }
        OldKraken.GuildRoster:Load()
        selectTargetRank(p, 6)
        p.selectVisibleButton.scripts.OnClick(p.selectVisibleButton)
        clickSecureButton(p.executeButton)
        assert(#macroExecutions == 3)
        assert(#macroExecutions[3] == 127, '256B combined must split at 127B, got ' .. #macroExecutions[3])
    ''')


def test_2_immutable_snapshot_and_deterministic_order():
    lua = setup_mass_rank_env()
    lua.execute('''
        rosterMembers = {
            { 'Self Player', 'GM', 0, 60, 'Паладин', 'Stormwind', '', '', true, nil, 'PALADIN' },
            { 'Zara', 'Initiate', 7, 60, 'Маг', 'SW', '', '', true, nil, 'MAGE' },
            { 'Alpha', 'Initiate', 7, 60, 'Маг', 'SW', '', '', true, nil, 'MAGE' },
            { 'Mila', 'Initiate', 7, 60, 'Маг', 'SW', '', '', true, nil, 'MAGE' },
            { 'Beta', 'Member', 3, 60, 'Маг', 'SW', '', '', true, nil, 'MAGE' },
        }
        local p = openMassRankPanel()
        selectTargetRank(p, 5) -- rank 7 -> 5 (2 steps)
        -- Filter to rank 7 only and select visible (Alpha, Mila, Zara)
        ToggleDropDownMenu(1, nil, p.fromDropdown)
        for _, item in ipairs(dropdownItems) do
            if item.value == '7' then item.func(); break end
        end
        p.selectVisibleButton.scripts.OnClick(p.selectVisibleButton)

        -- Start wave 1 (locks immutable snapshot: Alpha, Mila, Zara)
        clickSecureButton(p.executeButton)
        assert(macroExecutions[1] == '/gpromote Alpha\\n/gpromote Mila\\n/gpromote Zara',
            'deterministic alphabetical order required')

        -- While in operation / after wave 1, change UI filters, search, and rosterData sort!
        OldKrakenMassRankSearchBox:SetText('Beta')
        OldKrakenMassRankSearchBox.scripts.OnTextChanged(OldKrakenMassRankSearchBox)
        ToggleDropDownMenu(1, nil, p.fromDropdown)
        for _, item in ipairs(dropdownItems) do
            if item.value == 'all' then item.func(); break end
        end
        OldKraken.DB.settings.roster.sort = 'level'
        OldKraken.DB.settings.roster.ascending = false
        OldKraken.GuildRoster:Render()

        -- Confirm wave 1
        applyLastRankMacro()
        OldKraken.GuildRoster:Load()

        -- Wave 2 must still target ONLY the immutable snapshot (Alpha, Mila, Zara), never Beta!
        clickSecureButton(p.executeButton)
        assert(macroExecutions[2] == '/gpromote Alpha\\n/gpromote Mila\\n/gpromote Zara',
            'wave 2 must use immutable snapshot regardless of UI filter/sort changes')
        applyLastRankMacro()
        OldKraken.GuildRoster:Load()
        assert(rosterMembers[5][3] == 3, 'Beta must remain untouched')
    ''')


def test_3_multi_step_confirmation_and_counters():
    lua = setup_mass_rank_env()
    lua.execute('''
        local p = openMassRankPanel()
        -- Member Seven is rank 7 -> target rank 5 (2 steps)
        selectTargetRank(p, 5)
        ToggleDropDownMenu(1, nil, p.fromDropdown)
        for _, item in ipairs(dropdownItems) do
            if item.value == '7' then item.func(); break end
        end
        p.selectVisibleButton.scripts.OnClick(p.selectVisibleButton)

        clickSecureButton(p.executeButton)
        assert(macroExecutions[1] == '/gpromote Member Seven')
        assert(not p.executeButton.enabled, 'button must be disabled while waiting')

        applyLastRankMacro()
        OldKraken.GuildRoster:Load()
        assert(rosterMembers[5][3] == 6, 'step 1 confirmed: rank 7 -> 6')
        assert(p.executeButton.enabled, 'button must re-enable for step 2')

        clickSecureButton(p.executeButton)
        assert(macroExecutions[2] == '/gpromote Member Seven')
        applyLastRankMacro()
        OldKraken.GuildRoster:Load()
        assert(rosterMembers[5][3] == 5, 'step 2 confirmed: rank 6 -> 5')
        assert(not p.executeButton.enabled, 'completed operation disables execute button')
        assert(p.macroText.text:find('Підтверджено: 2 · Відправлено: 2 · Невідомо: 0', 1, true),
            'expected accurate counters in summary: ' .. tostring(p.summaryText.text))
    ''')


def test_4_and_5_partial_confirmation_timeout_unknown_and_no_auto_retry():
    lua = setup_mass_rank_env()
    lua.execute('''
        rosterMembers = {
            { 'Self Player', 'GM', 0, 60, 'Паладин', 'Stormwind', '', '', true, nil, 'PALADIN' },
            { 'Alpha', 'Initiate', 7, 60, 'Маг', 'SW', '', '', true, nil, 'MAGE' },
            { 'Beta', 'Initiate', 7, 60, 'Маг', 'SW', '', '', true, nil, 'MAGE' },
        }
        local p = openMassRankPanel()
        selectTargetRank(p, 6)
        p.selectVisibleButton.scripts.OnClick(p.selectVisibleButton)

        -- Partial confirmation: Alpha confirms, Beta times out -> Beta becomes unknown, queue stops, NO auto retry
        clickSecureButton(p.executeButton)
        assert(#macroExecutions == 1)
        -- Only Alpha changes rank on server
        rosterMembers[2][3] = 6
        rosterMembers[2][2] = 'Rank 6'
        OldKraken.GuildRoster:Load()

        -- Exhaust all confirmation retries (0.5s initial + 5 retries)
        while #timers > 0 do
            runNextTimer()
        end
        assert(not p.executeButton.enabled, 'partial timeout must stop operation')
        assert(p.macroText.text:find('Підтверджено: 1 · Відправлено: 2 · Невідомо: 1', 1, true),
            'unknown must NOT count as confirmed: ' .. tostring(p.summaryText.text))
        assert(#macroExecutions == 1, 'must never auto-retry ambiguous command')

        -- Check row statuses: Alpha is confirmed, Beta is unknown (never left in sending!)
        local alphaStatus, betaStatus
        for _, row in ipairs(p.rows) do
            if row.entry and row.entry.member.name == 'Alpha' then alphaStatus = row.statusText.text end
            if row.entry and row.entry.member.name == 'Beta' then betaStatus = row.statusText.text end
        end
        assert(alphaStatus == '[OK] Підтверджено ростером')
        assert(betaStatus == '[?] Результат невідомий')

        -- Full timeout (0 confirmed): both become unknown
        for _, child in ipairs(frames) do
            if child.parent == p and child.text == 'Скинути' then child.scripts.OnClick(child) end
        end
        rosterMembers[2][3] = 7; rosterMembers[2][2] = 'Initiate'
        OldKraken.GuildRoster:Load()
        selectTargetRank(p, 6)
        p.selectVisibleButton.scripts.OnClick(p.selectVisibleButton)
        clickSecureButton(p.executeButton)
        assert(#macroExecutions == 2)
        while #timers > 0 do
            runNextTimer()
        end
        assert(p.macroText.text:find('Підтверджено: 0 · Відправлено: 2 · Невідомо: 2', 1, true),
            'full timeout counters mismatch: ' .. tostring(p.summaryText.text))
        assert(#macroExecutions == 2, 'must never auto-retry after full timeout')
    ''')


def test_6_external_rank_change_between_waves_detected_by_fresh_read():
    lua = setup_mass_rank_env()
    lua.execute('''
        local p = openMassRankPanel()
        selectTargetRank(p, 5)
        ToggleDropDownMenu(1, nil, p.fromDropdown)
        for _, item in ipairs(dropdownItems) do
            if item.value == '7' then item.func(); break end
        end
        p.selectVisibleButton.scripts.OnClick(p.selectVisibleButton)

        -- Wave 1 succeeds (7 -> 6)
        clickSecureButton(p.executeButton)
        applyLastRankMacro()
        OldKraken.GuildRoster:Load()
        assert(rosterMembers[5][3] == 6)

        -- External rank change happens in WoW API WITHOUT calling Roster:Load() (stale rosterData!)
        rosterMembers[5][3] = 4
        rosterMembers[5][2] = 'Rank 4'

        -- Clicking Execute for Wave 2 must read fresh GetGuildRosterInfo, detect unexpected rank 4 != 6,
        -- abort without sending macro, and stop operation!
        clickSecureButton(p.executeButton)
        assert(#macroExecutions == 1, 'stale macro must NOT be sent when live rank changed externally')
        assert(not p.executeButton.enabled)
        assert(p.summaryText.text:find('Неочікуваний ранг для Member Seven', 1, true),
            'expected unexpected rank stop reason, got: ' .. tostring(p.summaryText.text))
    ''')


def test_7_missing_member_unexpected_rank_and_permission_loss():
    lua = setup_mass_rank_env()
    lua.execute('''
        rosterMembers = {
            { 'Self Player', 'GM', 0, 60, 'Паладин', 'Stormwind', '', '', true, nil, 'PALADIN' },
            { 'Alpha', 'Initiate', 7, 60, 'Маг', 'SW', '', '', true, nil, 'MAGE' },
            { 'Beta', 'Initiate', 7, 60, 'Маг', 'SW', '', '', true, nil, 'MAGE' },
        }
        local p = openMassRankPanel()
        selectTargetRank(p, 6)
        p.selectVisibleButton.scripts.OnClick(p.selectVisibleButton)

        -- Case A: Alpha disappears during waiting, Beta is still at rank 7 -> Beta must NOT stay in 'sending'
        clickSecureButton(p.executeButton)
        table.remove(rosterMembers, 2) -- Alpha removed
        OldKraken.GuildRoster:Load()
        assert(not p.executeButton.enabled)
        local alphaSt, betaSt
        for _, row in ipairs(p.rows) do
            if row.entry and row.entry.member.name == 'Alpha' then alphaSt = row.statusText.text end
            if row.entry and row.entry.member.name == 'Beta' then betaSt = row.statusText.text end
        end
        assert(alphaSt == '[X] Зупинено', 'disappeared target must be error, got: ' .. tostring(alphaSt))
        assert(betaSt == '[?] Результат невідомий', 'remaining wave target must not stay sending, got: ' .. tostring(betaSt))

        -- Case B: Permission lost before wave execution
        for _, child in ipairs(frames) do
            if child.parent == p and child.text == 'Скинути' then child.scripts.OnClick(child) end
        end
        canGuildPromoteVal = false
        OldKraken.GuildRoster:Load()
        -- Even if previously selected, PreClick must refuse to send when permission is lost
        canGuildPromoteVal = true
        OldKraken.GuildRoster:Load()
        selectTargetRank(p, 6)
        p.selectVisibleButton.scripts.OnClick(p.selectVisibleButton)
        canGuildPromoteVal = false
        clickSecureButton(p.executeButton)
        assert(#macroExecutions == 1, 'must not execute when promote permission is lost')
        assert(not p.executeButton.enabled)
    ''')


def test_8_combat_lockdown_refusal_preserves_confirmed_state():
    lua = setup_mass_rank_env()
    lua.execute('''
        local p = openMassRankPanel()
        selectTargetRank(p, 5)
        ToggleDropDownMenu(1, nil, p.fromDropdown)
        for _, item in ipairs(dropdownItems) do
            if item.value == '7' then item.func(); break end
        end
        p.selectVisibleButton.scripts.OnClick(p.selectVisibleButton)

        -- Wave 1 completes
        clickSecureButton(p.executeButton)
        applyLastRankMacro()
        OldKraken.GuildRoster:Load()
        assert(#macroExecutions == 1)

        -- Enter combat before Wave 2
        inCombatLockdown = true
        clickSecureButton(p.executeButton)
        assert(#macroExecutions == 1, 'must not execute macro in combat')
        assert(p.executeButton:GetAttribute('type') == nil)
        assert(p.executeButton:GetAttribute('macrotext') == nil)
        assert(p.summaryText.text:find('Неможливо змінювати ранги під час бою', 1, true))
        assert(p.macroText.text:find('Підтверджено: 1', 1, true), 'confirmed wave 1 must be preserved')

        -- Leave combat and finish Wave 2
        inCombatLockdown = false
        clickSecureButton(p.executeButton)
        assert(#macroExecutions == 2)
        applyLastRankMacro()
        OldKraken.GuildRoster:Load()
        assert(rosterMembers[5][3] == 5)
    ''')


def test_9_hide_panel_and_tab_switch_neutralize_stale_callbacks_and_preserve_history():
    lua = setup_mass_rank_env()
    lua.execute('''
        local p = openMassRankPanel()
        selectTargetRank(p, 5)
        ToggleDropDownMenu(1, nil, p.fromDropdown)
        for _, item in ipairs(dropdownItems) do
            if item.value == '7' then item.func(); break end
        end
        p.selectVisibleButton.scripts.OnClick(p.selectVisibleButton)

        -- Wave 1 confirms
        clickSecureButton(p.executeButton)
        applyLastRankMacro()
        OldKraken.GuildRoster:Load()

        -- Wave 2 starts waiting (schedules 0.5s timer)
        local beforeWave2Timers = #timers
        clickSecureButton(p.executeButton)
        assert(#timers == beforeWave2Timers + 1)
        local staleTimer = timers[#timers]

        -- User switches tab (hides massRankPanel)
        OldKrakenRosterFrame.showRosterTab()
        assert(not p:IsShown())

        -- User reopens tab, resets, and starts a brand new operation
        OldKrakenRosterFrame.massRankSubTab.scripts.OnClick(OldKrakenRosterFrame.massRankSubTab)
        assert(p.macroText.text:find('Підтверджено: 1', 1, true), 'confirmed history must be preserved on reopen')
        for _, child in ipairs(frames) do
            if child.parent == p and child.text == 'Скинути' then child.scripts.OnClick(child) end
        end
        ToggleDropDownMenu(1, nil, p.fromDropdown)
        for _, item in ipairs(dropdownItems) do
            if item.value == 'all' then item.func(); break end
        end
        selectTargetRank(p, 5)
        p.selectVisibleButton.scripts.OnClick(p.selectVisibleButton)
        clickSecureButton(p.executeButton)

        -- Now fire the old stale timer from before hide/reset: it must NOT mutate the new operation!
        local beforeTimers = #timers
        staleTimer.fn()
        assert(#timers == beforeTimers, 'stale timer must not schedule retries on new operation')
        assert(p.summaryText.text:find('Хвиля #1: очікування', 1, true))
    ''')


def test_10_lookup_caching_and_scroll_hot_path_and_enus_localization():
    lua = setup_mass_rank_env(lang='enUS')
    lua.execute('''
        -- Populate 200 members (some with alt groups, most without)
        rosterMembers = {
            { 'Self Player', 'GM', 0, 60, 'Paladin', 'Stormwind', '', '', true, nil, 'PALADIN' },
        }
        for i = 1, 200 do
            table.insert(rosterMembers, {
                string.format('Member %03d', i), 'Initiate', 7, 60, 'Mage', 'SW', '', '', true, nil, 'MAGE'
            })
        end
        local lookupCalls = 0
        OldKraken.GuildRosterAlts = {
            GetMemberGroup = function(_, name)
                lookupCalls = lookupCalls + 1
                if name == 'Member 001' then
                    return { main = 'Member 001', members = { 'Member 001', 'Member 002' } }
                end
                return nil
            end,
        }

        local p = openMassRankPanel()
        -- Verify enUS localization (no Ukrainian text on visible labels)
        assert(p.executeButton.text == 'Change ranks', 'expected enUS Change ranks, got: ' .. tostring(p.executeButton.text))
        assert(p.selectVisibleButton.text == 'Select visible', 'expected enUS Select visible, got: ' .. tostring(p.selectVisibleButton.text))
        assert(p.clearSelectionButton.text == 'Clear selection', 'expected enUS Clear selection, got: ' .. tostring(p.clearSelectionButton.text))
        assert(p.bytesText.text == 'Macro: 0 / 255 B', 'expected enUS Macro bytes, got: ' .. tostring(p.bytesText.text))

        local callsAfterOpen = lookupCalls
        assert(callsAfterOpen <= 12, 'initial render must only look up visible rows, got ' .. callsAfterOpen)

        -- Sub-row scroll (offset 5, 10) must do 0 lookups
        p.scroll:SetVerticalScroll(5)
        p.scroll.scripts.OnVerticalScroll(p.scroll, 5)
        p.scroll:SetVerticalScroll(10)
        p.scroll.scripts.OnVerticalScroll(p.scroll, 10)
        assert(lookupCalls == callsAfterOpen, 'sub-row scroll must not perform lookups')

        -- Scroll down through all 200 rows, then scroll BACK UP to rows that had negative lookups
        for off = 30, 5000, 300 do
            p.scroll:SetVerticalScroll(off)
            p.scroll.scripts.OnVerticalScroll(p.scroll, off)
        end
        local callsAfterDown = lookupCalls
        p.scroll:SetVerticalScroll(0)
        p.scroll.scripts.OnVerticalScroll(p.scroll, 0)
        assert(lookupCalls == callsAfterDown,
            'scrolling back to already-resolved rows (including negative lookups) must not re-query GetMemberGroup')
    ''')


def test_11_fail_closed_when_self_missing_from_live_snapshot():
    lua = setup_mass_rank_env()
    lua.execute('''
        local p = openMassRankPanel()
        selectTargetRank(p, 5)
        ToggleDropDownMenu(1, nil, p.fromDropdown)
        for _, item in ipairs(dropdownItems) do
            if item.value == '7' then item.func(); break end
        end
        p.selectVisibleButton.scripts.OnClick(p.selectVisibleButton)

        -- Remove Self Player from live API snapshot while cached rosterData still has Self Player (rank 0).
        local savedSelf = table.remove(rosterMembers, 1)
        assert(savedSelf[1] == 'Self Player')

        -- PreClick must fail closed: no snapshot accepted, no macro prepared/sent, operation stopped.
        local preClick = p.executeButton.scripts.PreClick
        preClick(p.executeButton)
        assert(p.executeButton:GetAttribute('type') == nil, 'type attribute must not be armed when self is missing from live snapshot')
        assert(p.executeButton:GetAttribute('macrotext') == nil, 'macrotext must not be prepared when self is missing from live snapshot')
        clickSecureButton(p.executeButton)
        assert(#macroExecutions == 0, 'macro must not be sent when self is missing from live snapshot')
        assert(not p.executeButton.enabled, 'operation must stop when self is missing from live snapshot')
        assert(p.summaryText.text:find('Не вдалося визначити ваш поточний ранг у гільдії.', 1, true),
            'expected missing self rank error, got: ' .. tostring(p.summaryText.text))
        assert(p.selectVisibleButton.enabled, 'snapshot must not be locked/accepted when initial live snapshot fails')

        -- Restore Self Player into live API snapshot, reset, and verify normal multi-wave flow works,
        -- then verify fail-closed if Self Player disappears from live snapshot before Wave 2.
        table.insert(rosterMembers, 1, savedSelf)
        for _, child in ipairs(frames) do
            if child.parent == p and child.text == 'Скинути' then child.scripts.OnClick(child) end
        end
        OldKraken.GuildRoster:Load()
        selectTargetRank(p, 5)
        ToggleDropDownMenu(1, nil, p.fromDropdown)
        for _, item in ipairs(dropdownItems) do
            if item.value == '7' then item.func(); break end
        end
        p.selectVisibleButton.scripts.OnClick(p.selectVisibleButton)

        -- Wave 1 succeeds with Self Player present in fresh snapshot.
        clickSecureButton(p.executeButton)
        assert(#macroExecutions == 1, 'wave 1 must execute when self is present in live snapshot')
        applyLastRankMacro()
        OldKraken.GuildRoster:Load()

        -- Now remove Self Player from live API only (cached rosterData still has Self Player).
        table.remove(rosterMembers, 1)
        p.executeButton.scripts.PreClick(p.executeButton)
        assert(p.executeButton:GetAttribute('type') == nil, 'wave 2 must not arm type when self is missing from live snapshot')
        assert(p.executeButton:GetAttribute('macrotext') == nil, 'wave 2 must not prepare macrotext when self is missing from live snapshot')
        clickSecureButton(p.executeButton)
        assert(#macroExecutions == 1, 'wave 2 must not send macro when self is missing from live snapshot')
        assert(not p.executeButton.enabled, 'operation must stop on wave 2 when self is missing from live snapshot')
        assert(p.summaryText.text:find('Не вдалося визначити ваш поточний ранг у гільдії.', 1, true),
            'expected missing self rank error on wave 2, got: ' .. tostring(p.summaryText.text))
    ''')


def test_12_dynamic_nine_ranks_and_reset_focus_guard():
    lua = setup_mass_rank_env()
    lua.execute('''
        GuildControlGetNumRanks = function() return 9 end
        local nineRanks = {
            'Гільдмайстер', 'Заступник', 'Офіцер', 'Розробник',
            'Ветеран', 'Рейдер', 'Твінк', 'Режим тиші', 'Новачок',
        }
        GuildControlGetRankName = function(i) return nineRanks[i] end

        rosterMembers = {
            { 'Self Player', 'Розробник', 3, 60, 'Hunter', 'Tanaris', '', '', true, false, 'HUNTER' },
            { 'Ninth Ranker', 'Новачок', 8, 25, 'Mage', 'Stormwind', '', '', false, false, 'MAGE' },
        }
        OldKraken.GuildRoster:Load()
        local p = openMassRankPanel()
        selectTargetRank(p, 6) -- Твінк
        assert(#(p.visibleCache or {}) == 1 and p.visibleCache[1].member.name == 'Ninth Ranker',
            'rankIndex 8 must be visible when guild has 9 ranks')
        p.selectVisibleButton.scripts.OnClick(p.selectVisibleButton)
        clickSecureButton(p.executeButton)
        assert(#macroExecutions == 1 and macroExecutions[1] == '/gpromote Ninth Ranker',
            'expected /gpromote for rankIndex 8, got: ' .. tostring(macroExecutions[1]))

        -- Confirm step 8 -> 7 -> 6
        rosterMembers[2][3] = 7
        rosterMembers[2][2] = 'Режим тиші'
        OldKraken.GuildRoster:Load()
        clickSecureButton(p.executeButton)
        rosterMembers[2][3] = 6
        rosterMembers[2][2] = 'Твінк'
        OldKraken.GuildRoster:Load()
        assert(p.rows[1].statusText.text:find('Підтверджено ростером', 1, true),
            'expected confirmed status for rankIndex 8 -> 6')

        -- Reset must not show searchHint while searchBox has focus
        p.searchBox.HasFocus = function() return true end
        p.searchHint:Hide()
        p.resetButton.scripts.OnClick(p.resetButton)
        assert(not p.searchHint:IsShown(), 'searchHint must stay hidden when searchBox has focus on Reset')

        p.searchBox.HasFocus = function() return false end
        p.resetButton.scripts.OnClick(p.resetButton)
        assert(p.searchHint:IsShown(), 'searchHint must show when searchBox is unfocused on Reset')
    ''')


def test_13_level_sort_indicator_missing_last_and_preserves_state():
    lua = setup_mass_rank_env()
    lua.execute('''
        rosterMembers = {
            { 'Self Player', 'GM', 0, 60, 'Паладин', 'Stormwind', '', '', true, nil, 'PALADIN' },
            { 'Zara', 'Initiate', 7, 20, 'Маг', 'SW', '', '', true, nil, 'MAGE' },
            { 'Alpha', 'Initiate', 7, 60, 'Маг', 'SW', '', '', true, nil, 'MAGE' },
            { 'Beta', 'Initiate', 7, 20, 'Маг', 'SW', '', '', true, nil, 'MAGE' },
            { 'NoLvlNil', 'Initiate', 7, nil, 'Маг', 'SW', '', '', true, nil, 'MAGE' },
            { 'NoLvlZero', 'Initiate', 7, 0, 'Маг', 'SW', '', '', true, nil, 'MAGE' },
            { 'NoLvlNeg', 'Initiate', 7, -5, 'Маг', 'SW', '', '', true, nil, 'MAGE' },
            { 'NoLvlFrac', 'Initiate', 7, 0.5, 'Маг', 'SW', '', '', true, nil, 'MAGE' },
            { 'NoLvlStr', 'Initiate', 7, 'abc', 'Маг', 'SW', '', '', true, nil, 'MAGE' },
            { 'Mid', 'Initiate', 7, '45', 'Маг', 'SW', '', '', true, nil, 'MAGE' },
            { 'Low', 'Initiate', 7, 5, 'Маг', 'SW', '', '', true, nil, 'MAGE' },
            { 'OtherRank', 'Member', 3, 1, 'Воїн', 'SW', '', '', true, nil, 'WARRIOR' },
            { 'NoLvlAlt', 'Initiate', 7, 0 / 0, 'Маг', 'SW', '', '', true, nil, 'MAGE' },
            { 'NoLvlInf', 'Initiate', 7, math.huge, 'Маг', 'SW', '', '', true, nil, 'MAGE' },
        }
        OldKraken.GuildRosterAlts = {
            GetMemberGroup = function(_, name)
                if name == 'NoLvlNil' or name == 'Mid' or name == 'Low' or name == 'Alpha' or name == 'Beta' or name == 'Zara' then
                    return { main = 'Alpha', members = { 'Alpha', 'Beta', 'Low', 'Mid', 'NoLvlNil', 'Zara' } }
                end
                return nil
            end,
        }
        OldKraken.DB.settings.roster.sort = 'name'
        OldKraken.DB.settings.roster.ascending = false

        local p = openMassRankPanel()
        local btn = p.levelHeaderButton
        assert(btn and btn.label and btn.label.text == 'РІВ.', 'interactive level header button must exist')
        -- Before the first click a neutral (muted) sortable indicator is shown on the left of the label
        assert(btn.sortArrow:IsShown(), 'neutral level sort indicator must be visible before first click')
        assert(btn.w == 45, 'level header button width must be 45, got ' .. tostring(btn.w))

        -- Apply active filters: fromRank=7, roleFilter='alt', targetRank=6
        selectTargetRank(p, 6)
        ToggleDropDownMenu(1, nil, p.fromDropdown)
        for _, item in ipairs(dropdownItems) do
            if item.value == '7' then item.func(); break end
        end
        ToggleDropDownMenu(1, nil, p.roleDropdown)
        for _, item in ipairs(dropdownItems) do
            if item.value == 'alt' then item.func(); break end
        end
        -- Check two members including a missing-level member (NoLvlNil and Mid)
        for _, row in ipairs(p.rows) do
            if row.entry and (row.entry.member.name == 'NoLvlNil' or row.entry.member.name == 'Mid') then
                row.checkBtn:SetChecked(true)
                row.checkBtn.scripts.OnClick(row.checkBtn)
            end
        end

        local function visibleNames()
            local out = {}
            for _, e in ipairs(p.visibleCache or {}) do out[#out + 1] = e.member.name end
            return table.concat(out, ',')
        end
        local function barWidths()
            local w = {}
            for i = 1, 3 do w[i] = btn.sortArrow.bars[i].w end
            return table.concat(w, ',')
        end
        local function checkedSet()
            local out = {}
            for _, row in ipairs(p.rows) do
                if row:IsShown() and row.entry and row.checkBtn:GetChecked() then
                    out[#out + 1] = row.entry.member.name
                end
            end
            table.sort(out)
            return table.concat(out, ',')
        end

        assert(barWidths() == '1,3,1', 'expected neutral indicator widths 1,3,1, got ' .. barWidths())

        -- 1st click: sort ascending by level; missing level (even though checked!) must stay at the end
        btn.scripts.OnClick(btn)
        assert(btn.sortArrow:IsShown(), 'arrow must show on ascending sort')
        assert(barWidths() == '1,3,5', 'expected ascending arrow widths 1,3,5, got ' .. barWidths())
        assert(visibleNames() == 'Low,Beta,Zara,Mid,NoLvlNil',
            'expected asc order with missing last and alpha tie-break, got ' .. visibleNames())
        assert(checkedSet() == 'Mid,NoLvlNil', 'selection must be preserved after asc sort: ' .. checkedSet())
        assert(p.countLabel.text:find('Показано: 5', 1, true), 'filters must stay active after asc sort')
        assert(OldKraken.DB.settings.roster.sort == 'name' and OldKraken.DB.settings.roster.ascending == false,
            'main roster sort settings must not be modified')

        -- 2nd click: sort descending by level; missing level still at the end
        btn.scripts.OnClick(btn)
        assert(btn.sortArrow:IsShown(), 'arrow must stay shown on descending sort')
        assert(barWidths() == '5,3,1', 'expected descending arrow widths 5,3,1, got ' .. barWidths())
        assert(visibleNames() == 'Mid,Beta,Zara,Low,NoLvlNil',
            'expected desc order with missing last and alpha tie-break, got ' .. visibleNames())
        assert(checkedSet() == 'Mid,NoLvlNil', 'selection must be preserved after desc sort: ' .. checkedSet())
        assert(p.countLabel.text:find('Показано: 5', 1, true), 'filters must stay active after desc sort')

        -- 3rd click: toggles back to ascending
        btn.scripts.OnClick(btn)
        assert(barWidths() == '1,3,5', 'expected 3rd click to toggle back to ascending')
        assert(visibleNames() == 'Low,Beta,Zara,Mid,NoLvlNil', 'expected asc order on 3rd click')

        -- Also verify all invalid level values display '—' and stay at end with roleFilter='all'
        ToggleDropDownMenu(1, nil, p.roleDropdown)
        for _, item in ipairs(dropdownItems) do
            if item.value == 'all' then item.func(); break end
        end
        local function checkInvalidAtEnd(label)
            local seenMissing = false
            for _, e in ipairs(p.visibleCache or {}) do
                local isMissing = e.member.name:sub(1, 5) == 'NoLvl'
                if isMissing then
                    seenMissing = true
                elseif seenMissing then
                    error(label .. ': valid level ' .. e.member.name .. ' appeared after missing level')
                end
            end
            assert(seenMissing, label .. ': expected missing level rows in visibleCache')
        end
        checkInvalidAtEnd('asc-all')
        btn.scripts.OnClick(btn) -- desc
        checkInvalidAtEnd('desc-all')
        for _, row in ipairs(p.rows) do
            if row:IsShown() and row.entry and row.entry.member.name:sub(1, 5) == 'NoLvl' then
                assert(row.levelText.text == '—', 'invalid level must display —, got ' .. tostring(row.levelText.text))
            end
        end

        -- Wave execution remains alphabetically ordered and unaffected by level sort
        clickSecureButton(p.executeButton)
        assert(macroExecutions[1] == '/gpromote Mid\\n/gpromote NoLvlNil',
            'mass rank wave order must stay alphabetical, got ' .. tostring(macroExecutions[1]))
    ''')


if __name__ == '__main__':
    test_1_wave_byte_packing_and_multibyte_names()
    test_2_immutable_snapshot_and_deterministic_order()
    test_3_multi_step_confirmation_and_counters()
    test_4_and_5_partial_confirmation_timeout_unknown_and_no_auto_retry()
    test_6_external_rank_change_between_waves_detected_by_fresh_read()
    test_7_missing_member_unexpected_rank_and_permission_loss()
    test_8_combat_lockdown_refusal_preserves_confirmed_state()
    test_9_hide_panel_and_tab_switch_neutralize_stale_callbacks_and_preserve_history()
    test_10_lookup_caching_and_scroll_hot_path_and_enus_localization()
    test_11_fail_closed_when_self_missing_from_live_snapshot()
    test_12_dynamic_nine_ranks_and_reset_focus_guard()
    test_13_level_sort_indicator_missing_last_and_preserves_state()
    print('Roster mass rank checks passed')
