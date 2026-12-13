from test_roster_kick import setup_env
from test_roster_rank_change import configure_rank_api


def _open_rank_dialog_lua(member_name, target_rank):
    return f"""
        local R = OldKraken.GuildRoster
        R:Show()
        local targetRow, profile
        for _, f in ipairs(frames) do
            if f.profilePanel then profile = f.profilePanel end
            if type(f.member) == 'table' and f.member.name == '{member_name}' then targetRow = f end
        end
        assert(profile ~= nil and targetRow ~= nil, 'target member row and profile must exist')
        targetRow.scripts.OnClick(targetRow, 'LeftButton')
        profile.rankButton.scripts.OnClick(profile.rankButton)
        local dlg = OldKrakenRankChangeFrame
        assert(dlg and dlg:IsShown())
        ToggleDropDownMenu(1, nil, dlg.rankDropdown)
        local option
        for _, item in ipairs(dropdownItems) do
            if item.value == {target_rank} then option = item; break end
        end
        assert(option ~= nil, 'target rank option must exist')
        option.func()
        assert(dlg.confirmButton.enabled)
    """


def test_single_step_promote_and_demote():
    lua = setup_env(lang='enUS')
    configure_rank_api(lua)
    lua.execute(_open_rank_dialog_lua('Member Three', 2) + """
        local dlg = OldKrakenRankChangeFrame
        local R = OldKraken.GuildRoster
        clickSecureButton(dlg.confirmButton)
        assert(#macroExecutions == 1 and macroExecutions[1] == '/gpromote Member Three')
        assert(not macroExecutions[1]:find('\\n', 1, true), 'must prepare exactly one slash command')
        assert(dlg:IsShown() and not dlg.confirmButton.enabled)
        applyLastRankMacro()
        R:Load()
        assert(not dlg:IsShown())

        profile_member = nil
        for _, f in ipairs(frames) do
            if f.profilePanel then profile_member = f.profilePanel.member end
        end
        assert(profile_member and profile_member.rankIndex == 2)
    """)

    lua.execute("""
        local profile
        for _, f in ipairs(frames) do
            if f.profilePanel then profile = f.profilePanel break end
        end
        profile.rankButton.scripts.OnClick(profile.rankButton)
        local dlg = OldKrakenRankChangeFrame
        ToggleDropDownMenu(1, nil, dlg.rankDropdown)
        local option
        for _, item in ipairs(dropdownItems) do
            if item.value == 3 then option = item; break end
        end
        assert(option ~= nil, 'target rank 3 option must exist')
        option.func()
        local R = OldKraken.GuildRoster
        local before = #macroExecutions
        clickSecureButton(dlg.confirmButton)
        assert(#macroExecutions == before + 1 and macroExecutions[#macroExecutions] == '/gdemote Member Three')
        assert(dlg:IsShown() and not dlg.confirmButton.enabled)
        applyLastRankMacro()
        R:Load()
        assert(not dlg:IsShown())
    """)


def test_multi_step_two_word_name_and_waiting_guard():
    lua = setup_env(lang='enUS')
    configure_rank_api(lua)
    lua.execute("""
        rosterMembers[#rosterMembers + 1] = { 'Hok Moon', 'Member', 3, 60, 'Воїн', 'Stormwind', '', '', true, nil, 'WARRIOR' }
    """)
    lua.execute(_open_rank_dialog_lua('Hok Moon', 1) + """
        local dlg = OldKrakenRankChangeFrame
        local R = OldKraken.GuildRoster

        -- Step 1: sends exactly one /gpromote with full two-word name.
        clickSecureButton(dlg.confirmButton)
        assert(#macroExecutions == 1 and macroExecutions[1] == '/gpromote Hok Moon')
        assert(dlg:IsShown() and not dlg.confirmButton.enabled)
        assert(dlg.statusText and dlg.statusText.text:find('Waiting for roster update', 1, true))

        -- Repeated click while waiting must NOT send a second command.
        clickSecureButton(dlg.confirmButton)
        assert(#macroExecutions == 1, 'repeated click during waiting must not emit a second command')
        assert(dlg.confirmButton:GetAttribute('type') == nil and dlg.confirmButton:GetAttribute('macrotext') == nil)

        -- Confirm step 1 via roster update (3 -> 2).
        applyLastRankMacro()
        R:Load()
        assert(dlg:IsShown() and dlg.confirmButton.enabled)
        assert(dlg.promptText.text == 'Current rank: Alt')

        -- Step 2: sends second /gpromote with full two-word name.
        clickSecureButton(dlg.confirmButton)
        assert(#macroExecutions == 2 and macroExecutions[2] == '/gpromote Hok Moon')
        assert(dlg:IsShown() and not dlg.confirmButton.enabled)
        applyLastRankMacro()
        R:Load()
        assert(not dlg:IsShown())
    """)

    # Now demote Hok Moon back 1 -> 3 via two confirmed steps.
    lua.execute("""
        local profile
        for _, f in ipairs(frames) do
            if f.profilePanel then profile = f.profilePanel break end
        end
        profile.rankButton.scripts.OnClick(profile.rankButton)
        local dlg = OldKrakenRankChangeFrame
        ToggleDropDownMenu(1, nil, dlg.rankDropdown)
        local option
        for _, item in ipairs(dropdownItems) do
            if item.value == 3 then option = item; break end
        end
        assert(option ~= nil, 'target rank 3 option must exist')
        option.func()
        local R = OldKraken.GuildRoster
        clickSecureButton(dlg.confirmButton)
        assert(#macroExecutions == 3 and macroExecutions[3] == '/gdemote Hok Moon')
        assert(dlg:IsShown() and not dlg.confirmButton.enabled)
        applyLastRankMacro()
        R:Load()
        assert(dlg:IsShown() and dlg.confirmButton.enabled)

        clickSecureButton(dlg.confirmButton)
        assert(#macroExecutions == 4 and macroExecutions[4] == '/gdemote Hok Moon')
        applyLastRankMacro()
        R:Load()
        assert(not dlg:IsShown())
    """)


def test_roster_update_without_rank_change_keeps_waiting_for_confirmation():
    lua = setup_env(lang='enUS')
    configure_rank_api(lua)
    lua.execute(_open_rank_dialog_lua('Member Three', 1) + """
        local dlg = OldKrakenRankChangeFrame
        local R = OldKraken.GuildRoster
        clickSecureButton(dlg.confirmButton)
        assert(#macroExecutions == 1)
        assert(dlg:IsShown() and not dlg.confirmButton.enabled)

        -- The first roster update may still expose rankIndex 3; keep waiting for fresh data.
        R:Load()
        assert(#macroExecutions == 1, 'must not re-submit the rank command while waiting')
        assert(dlg:IsShown() and not dlg.confirmButton.enabled)
        assert(dlg.statusText.text == 'Waiting for roster update...')
        clickSecureButton(dlg.confirmButton)
        assert(#macroExecutions == 1, 'waiting operation must not arm a duplicate command')
    """)


def test_unexpected_rank_change_and_permission_loss_stop_operation():
    # Case 1: rank moves in opposite direction during waiting
    lua = setup_env(lang='enUS')
    configure_rank_api(lua)
    lua.execute(_open_rank_dialog_lua('Member Three', 1) + """
        local dlg = OldKrakenRankChangeFrame
        local R = OldKraken.GuildRoster
        clickSecureButton(dlg.confirmButton)
        assert(#macroExecutions == 1)

        -- External demote 3 -> 4 instead of expected 3 -> 2
        for _, m in ipairs(rosterMembers) do
            if m[1] == 'Member Three' then m[3] = 4; m[2] = 'Rank 4' end
        end
        R:Load()
        assert(dlg:IsShown() and not dlg.confirmButton.enabled)
        assert(dlg.statusText.text:find('Unexpected rank change', 1, true))
        clickSecureButton(dlg.confirmButton)
        assert(#macroExecutions == 1)
    """)

    # Case 2: rank skips target (3 -> 0 when target was 1)
    lua = setup_env(lang='enUS')
    configure_rank_api(lua)
    lua.execute(_open_rank_dialog_lua('Member Three', 1) + """
        local dlg = OldKrakenRankChangeFrame
        local R = OldKraken.GuildRoster
        clickSecureButton(dlg.confirmButton)
        for _, m in ipairs(rosterMembers) do
            if m[1] == 'Member Three' then m[3] = 0; m[2] = 'GM' end
        end
        R:Load()
        assert(dlg:IsShown() and not dlg.confirmButton.enabled)
        assert(dlg.statusText.text:find('Unexpected rank change', 1, true))
    """)

    # Case 3: step 1 succeeds (3 -> 2), but permissions are lost before step 2
    lua = setup_env(lang='enUS')
    configure_rank_api(lua)
    lua.execute(_open_rank_dialog_lua('Member Three', 1) + """
        local dlg = OldKrakenRankChangeFrame
        local R = OldKraken.GuildRoster
        clickSecureButton(dlg.confirmButton)
        applyLastRankMacro()
        canGuildPromoteVal = false
        R:Load()
        assert(dlg:IsShown() and not dlg.confirmButton.enabled)
        assert(dlg.statusText.text:find('Insufficient permissions', 1, true))
        clickSecureButton(dlg.confirmButton)
        assert(#macroExecutions == 1)
    """)


def test_member_disappears_during_waiting_stops_operation():
    lua = setup_env(lang='enUS')
    configure_rank_api(lua)
    lua.execute(_open_rank_dialog_lua('Member Three', 1) + """
        local dlg = OldKrakenRankChangeFrame
        local R = OldKraken.GuildRoster
        clickSecureButton(dlg.confirmButton)
        for i = #rosterMembers, 1, -1 do
            if rosterMembers[i][1] == 'Member Three' then table.remove(rosterMembers, i) end
        end
        R:Load()
        assert(dlg:IsShown() and not dlg.confirmButton.enabled)
        assert(dlg.statusText.text:find('no longer in the guild roster', 1, true))
        clickSecureButton(dlg.confirmButton)
        assert(#macroExecutions == 1)
    """)


def test_cancel_during_waiting_clears_state_and_attributes():
    lua = setup_env(lang='enUS')
    configure_rank_api(lua)
    lua.execute(_open_rank_dialog_lua('Member Three', 1) + """
        local dlg = OldKrakenRankChangeFrame
        local R = OldKraken.GuildRoster
        clickSecureButton(dlg.confirmButton)
        assert(#macroExecutions == 1)
        assert(dlg:IsShown() and not dlg.confirmButton.enabled)

        dlg.cancelButton.scripts.OnClick(dlg.cancelButton)
        assert(not dlg:IsShown())
        assert(dlg.confirmButton:GetAttribute('type') == nil)
        assert(dlg.confirmButton:GetAttribute('macrotext') == nil)

        -- Delayed roster update after cancel must not reopen or emit commands
        applyLastRankMacro()
        R:Load()
        assert(not dlg:IsShown())
        assert(#macroExecutions == 1)
    """)


def test_combat_lockdown_blocks_arming_without_setattribute():
    lua = setup_env(lang='enUS')
    configure_rank_api(lua)
    lua.execute(_open_rank_dialog_lua('Member Three', 2) + """
        local dlg = OldKrakenRankChangeFrame
        inCombatLockdown = true
        clickSecureButton(dlg.confirmButton)
        assert(#macroExecutions == 0)
        assert(dlg:IsShown() and dlg.confirmButton.enabled)
        inCombatLockdown = false
    """)


if __name__ == '__main__':
    test_single_step_promote_and_demote()
    test_multi_step_two_word_name_and_waiting_guard()
    test_roster_update_without_rank_change_keeps_waiting_for_confirmation()
    test_unexpected_rank_change_and_permission_loss_stop_operation()
    test_member_disappears_during_waiting_stops_operation()
    test_cancel_during_waiting_clears_state_and_attributes()
    test_combat_lockdown_blocks_arming_without_setattribute()
    print('Roster stepwise rank checks passed')
