from test_roster_kick import setup_env


def configure_rank_api(lua):
    lua.execute("""
        canGuildPromoteVal = true
        canGuildDemoteVal = true
        guildRankNames = {
            'GM', 'Officer', 'Alt', 'Member',
            'Rank 4', 'Rank 5', 'Rank 6', 'Initiate',
        }
        function CanGuildPromote() return canGuildPromoteVal end
        function CanGuildDemote() return canGuildDemoteVal end
        function GuildControlGetNumRanks() return #guildRankNames end
        function GuildControlGetRankName(index) return guildRankNames[index] end

        function applyLastRankMacro()
            local macro = macroExecutions[#macroExecutions]
            for line in macro:gmatch('[^' .. string.char(10) .. ']+') do
                local command, targetName = line:match('^/(%a+) (.+)$')
                if command == 'gpromote' or command == 'gdemote' then
                    for _, member in ipairs(rosterMembers) do
                        if member[1] == targetName then
                            member[3] = member[3] + (command == 'gpromote' and -1 or 1)
                            member[2] = guildRankNames[member[3] + 1]
                        end
                    end
                end
            end
        end
    """)


def test_rank_change_multi_step_promote_and_demote():
    lua = setup_env(lang='enUS')
    configure_rank_api(lua)
    lua.execute("""
        local R = OldKraken.GuildRoster
        R:Show()
        targetRow = nil
        profile = nil
        for _, f in ipairs(frames) do
            if f.profilePanel then profile = f.profilePanel end
            if type(f.member) == 'table' and f.member.name == 'Member Three' then targetRow = f end
        end
        assert(profile ~= nil and targetRow ~= nil)
        targetRow.scripts.OnClick(targetRow, 'LeftButton')
        assert(profile.rankButton:IsShown() and profile.rankButton.enabled)
        assert(profile.rankButton.text == 'Change Rank')

        -- Rank 3 -> rank 1: each click submits a single /gpromote line and waits for roster confirmation.
        profile.rankButton.scripts.OnClick(profile.rankButton)
        local dlg = OldKrakenRankChangeFrame
        assert(dlg and dlg:IsShown())
        assert(dlg.promptText.text == 'Current rank: Member')
        ToggleDropDownMenu(1, nil, dlg.rankDropdown)
        local option
        for _, item in ipairs(dropdownItems) do
            if item.value == 1 then option = item; break end
        end
        assert(option ~= nil)
        option.func()
        assert(dlg.confirmButton.enabled)
        clickSecureButton(dlg.confirmButton)
        assert(macroExecutions[#macroExecutions] == '/gpromote Member Three')
        assert(dlg.confirmButton:GetAttribute('type') == nil and dlg.confirmButton:GetAttribute('macrotext') == nil)
        assert(dlg:IsShown() and not dlg.confirmButton.enabled)
        applyLastRankMacro()
        R:Load()
        assert(profile.member.rankIndex == 2, 'first promote must move rank 3 to rank 2')
        assert(dlg:IsShown() and dlg.confirmButton.enabled)

        clickSecureButton(dlg.confirmButton)
        assert(macroExecutions[#macroExecutions] == '/gpromote Member Three')
        applyLastRankMacro()
        R:Load()
        assert(profile.member.rankIndex == 1, 'second promote must move rank 2 to rank 1')
        assert(not dlg:IsShown())

        -- Rank 1 -> rank 3: each click submits a single /gdemote line and waits for roster confirmation.
        profile.rankButton.scripts.OnClick(profile.rankButton)
        assert(dlg:IsShown())
        ToggleDropDownMenu(1, nil, dlg.rankDropdown)
        option = nil
        for _, item in ipairs(dropdownItems) do
            if item.value == 3 then option = item; break end
        end
        assert(option ~= nil)
        option.func()
        clickSecureButton(dlg.confirmButton)
        assert(macroExecutions[#macroExecutions] == '/gdemote Member Three')
        assert(dlg:IsShown() and not dlg.confirmButton.enabled)
        applyLastRankMacro()
        R:Load()
        assert(profile.member.rankIndex == 2)
        assert(dlg:IsShown() and dlg.confirmButton.enabled)

        clickSecureButton(dlg.confirmButton)
        assert(macroExecutions[#macroExecutions] == '/gdemote Member Three')
        applyLastRankMacro()
        R:Load()
        assert(profile.member.rankIndex == 3, 'two confirmed demote steps must move rank 1 to rank 3')
        assert(not dlg:IsShown())
    """)


def test_rank_change_waits_for_fresh_roster_after_stale_update():
    lua = setup_env(lang='enUS')
    configure_rank_api(lua)
    lua.execute("""
        local R = OldKraken.GuildRoster
        R:Show()
        local profile, targetRow
        for _, f in ipairs(frames) do
            if f.profilePanel then profile = f.profilePanel end
            if type(f.member) == 'table' and f.member.name == 'Member Three' then targetRow = f end
        end
        assert(profile ~= nil and targetRow ~= nil)
        targetRow.scripts.OnClick(targetRow, 'LeftButton')
        profile.rankButton.scripts.OnClick(profile.rankButton)
        local dlg = OldKrakenRankChangeFrame
        ToggleDropDownMenu(1, nil, dlg.rankDropdown)
        local option
        for _, item in ipairs(dropdownItems) do
            if item.value == 1 then option = item; break end
        end
        assert(option ~= nil)
        option.func()
        clickSecureButton(dlg.confirmButton)
        assert(dlg:IsShown() and not dlg.confirmButton.enabled)

        -- The first roster read can still contain the old rank. It must not abort the operation.
        R:Load()
        assert(dlg:IsShown() and not dlg.confirmButton.enabled)
        assert(dlg.statusText.text == 'Waiting for roster update...')

        applyLastRankMacro()
        R:Load()
        assert(profile.member.rankIndex == 2, 'fresh roster data must confirm the first rank step')
        assert(dlg:IsShown() and dlg.confirmButton.enabled)
    """)
    

def test_rank_change_stops_after_bounded_stale_roster_retries():
    lua = setup_env(lang='enUS')
    configure_rank_api(lua)
    lua.execute("""
        local R = OldKraken.GuildRoster
        R:Show()
        local profile, targetRow
        for _, f in ipairs(frames) do
            if f.profilePanel then profile = f.profilePanel end
            if type(f.member) == 'table' and f.member.name == 'Member Three' then targetRow = f end
        end
        targetRow.scripts.OnClick(targetRow, 'LeftButton')
        profile.rankButton.scripts.OnClick(profile.rankButton)
        local dlg = OldKrakenRankChangeFrame
        ToggleDropDownMenu(1, nil, dlg.rankDropdown)
        local option
        for _, item in ipairs(dropdownItems) do
            if item.value == 1 then option = item; break end
        end
        option.func()
        clickSecureButton(dlg.confirmButton)

        for i = 1, 6 do
            R:Load()
        end
        assert(dlg:IsShown() and not dlg.confirmButton.enabled)
        assert(dlg.statusText.text ~= 'Waiting for roster update...')
    """)

def test_rank_change_obeys_native_permissions_and_rank_boundaries():
    lua = setup_env()
    configure_rank_api(lua)
    lua.execute("""
        local R = OldKraken.GuildRoster
        R:Show()
        local target = {name = 'Member Three', rankIndex = 3}
        assert(R:CanChangeMemberRank(target, 1))
        assert(R:CanChangeMemberRank(target, 5))
        assert(not R:CanChangeMemberRank(target, 3))
        assert(not R:CanChangeMemberRank({name = 'Self Player', rankIndex = 3}, 1))
        assert(not R:CanChangeMemberRank(target, 0), 'rank 0 is not reachable by a rank 0 player')
        assert(not R:CanChangeMemberRank({name = 'Other GM', rankIndex = 0}, 1))

        canGuildPromoteVal = false
        assert(not R:CanChangeMemberRank(target, 1))
        canGuildPromoteVal = true
        canGuildDemoteVal = false
        assert(not R:CanChangeMemberRank(target, 5))
    """)


def test_rank_change_rechecks_permissions_before_arming_secure_macro():
    lua = setup_env()
    configure_rank_api(lua)
    lua.execute("""
        local R = OldKraken.GuildRoster
        R:Show()
        local profile, targetRow
        for _, f in ipairs(frames) do
            if f.profilePanel then profile = f.profilePanel end
            if type(f.member) == 'table' and f.member.name == 'Member Three' then targetRow = f end
        end
        targetRow.scripts.OnClick(targetRow, 'LeftButton')
        profile.rankButton.scripts.OnClick(profile.rankButton)
        local dlg = OldKrakenRankChangeFrame
        ToggleDropDownMenu(1, nil, dlg.rankDropdown)
        local option
        for _, item in ipairs(dropdownItems) do if item.value == 5 then option = item; break end end
        assert(option ~= nil)
        option.func()
        canGuildDemoteVal = false
        clickSecureButton(dlg.confirmButton)
        assert(#macroExecutions == 0, 'permission loss must prevent macro execution')
        assert(dlg:IsShown() and not dlg.confirmButton.enabled)
    """)


def test_rank_change_aborts_if_member_disappears_before_confirmation():
    lua = setup_env()
    configure_rank_api(lua)
    lua.execute("""
        local R = OldKraken.GuildRoster
        R:Show()
        local profile, targetRow
        for _, f in ipairs(frames) do
            if f.profilePanel then profile = f.profilePanel end
            if type(f.member) == 'table' and f.member.name == 'Member Three' then targetRow = f end
        end
        targetRow.scripts.OnClick(targetRow, 'LeftButton')
        profile.rankButton.scripts.OnClick(profile.rankButton)
        local dlg = OldKrakenRankChangeFrame
        ToggleDropDownMenu(1, nil, dlg.rankDropdown)
        local option
        for _, item in ipairs(dropdownItems) do if item.value == 7 then option = item; break end end
        assert(option ~= nil)
        option.func()

        for i = #rosterMembers, 1, -1 do
            if rosterMembers[i][1] == 'Member Three' then table.remove(rosterMembers, i) end
        end
        R:Load()
        clickSecureButton(dlg.confirmButton)
        assert(#macroExecutions == 0, 'missing roster member must not receive a rank command')
        assert(dlg:IsShown() and not dlg.confirmButton.enabled)
    """)


if __name__ == '__main__':
    test_rank_change_multi_step_promote_and_demote()
    test_rank_change_waits_for_fresh_roster_after_stale_update()
    test_rank_change_stops_after_bounded_stale_roster_retries()
    test_rank_change_obeys_native_permissions_and_rank_boundaries()
    test_rank_change_rechecks_permissions_before_arming_secure_macro()
    test_rank_change_aborts_if_member_disappears_before_confirmation()
    print('Roster rank change checks passed')
