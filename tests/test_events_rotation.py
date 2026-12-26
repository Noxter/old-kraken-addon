#!/usr/bin/env python3
"""Tests for custom raid event boss rotation MVP."""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'tests'))

from test_events_attendance_notes import make_client


def make_env(player_name='Alice'):
    lua = make_client(player_name, embedded=True)
    lua.execute("""
        _RAID_MEMBERS = {}
        _IS_IN_RAID = false
        UnitClass = function() return 'Warrior', 'WARRIOR', 1 end
        IsInRaid = function() return _IS_IN_RAID end
        GetNumGroupMembers = function() return #_RAID_MEMBERS end
        GetRaidRosterInfo = function(i)
            local m = _RAID_MEMBERS[i]
            if not m then return nil end
            return m.name, m.rank or 0, m.subgroup or 1, 60, m.className or 'Warrior', m.classFile or 'WARRIOR'
        end
        _LAST_SHOWN_PAGE = nil
        local origShowPage = OldKraken.UIHub.ShowPage
        OldKraken.UIHub.ShowPage = function(self, key)
            _LAST_SHOWN_PAGE = key
            if origShowPage then return origShowPage(self, key) end
        end
    """)
    for fname in ('GuildStatics.lua', 'GuildStaticsUI.lua'):
        with open(os.path.join(ROOT, fname), 'r', encoding='utf-8') as f:
            lua.execute(f.read())
    lua.execute("""
        if OldKraken.GuildStatics and OldKraken.GuildStatics.Initialize then
            OldKraken.GuildStatics:Initialize()
        end
    """)
    return lua


def test_event_rotation_mvp():
    lua = make_env('Alice')
    lua.execute("""
        local ev = OldKraken.GuildEvents
        local st = OldKraken.GuildStatics
        assert(ev and st, 'modules must load')

        OldKraken.UIHub:ShowPage('events')
        local ui = OldKrakenEventsFrame
        assert(ui, 'events UI frame must exist')

        local ok, key = ev:Create('Custom MC', 'Raid run', GetServerTime() + 7200, 'raid', 20, '')
        assert(ok and key, 'event must be created')

        local profile = 'Test Realm\\001Guild\\001Alice Test Realm'
        local store = OldKraken.DB.events.guildCalendarV1[profile]
        local e = store.owned[key]
        assert(e, 'owned event must exist')

        -- Populate mixed signups: accepted, reserve, maybe (tentative), pending, rejected
        e.people = {
            ['Alice Test Realm'] = 'tank',
            ['TankOne Test Realm'] = 'tank',
            ['HealOne Test Realm'] = 'healer',
            ['DpsOne Test Realm'] = 'dps',
            ['ResOne Test Realm'] = 'dps',
            ['MaybeOne Test Realm'] = 'dps',
            ['PendingOne Test Realm'] = 'healer',
            ['RejOne Test Realm'] = 'dps',
            ['FlexOne Test Realm'] = 'flex',
        }
        e.statuses = {
            ['Alice Test Realm'] = 'accepted',
            ['TankOne Test Realm'] = 'accepted',
            ['HealOne Test Realm'] = 'accepted',
            ['DpsOne Test Realm'] = 'accepted',
            ['ResOne Test Realm'] = 'reserve',
            ['MaybeOne Test Realm'] = 'accepted',
            ['PendingOne Test Realm'] = 'pending',
            ['RejOne Test Realm'] = 'rejected',
            ['FlexOne Test Realm'] = 'accepted',
        }
        e.attendance = {
            ['MaybeOne Test Realm'] = 'maybe',
        }

        -- Owner sees Rotation button on active event
        ev:ShowEvent(key)
        assert(ui.rotationBtn and ui.rotationBtn:IsShown() == true, 'owner must see rotation button')

        local target = ev:GetRotationTarget(key)
        assert(target, 'owner must get rotation target')
        assert(target.isEvent == true and target.pruneUnlisted == true)
        assert(target.size == 20)
        assert(target.name == 'Custom MC')

        -- Verify roster filtering & role mapping
        local byName = {}
        for _, m in ipairs(target.roster) do byName[m.name] = m end
        assert(byName['Alice Test Realm'] and byName['Alice Test Realm'].classFile == 'WARRIOR', 'event rotation must resolve classFile for colors')
        assert(byName['TankOne Test Realm'] and byName['TankOne Test Realm'].role == 'T' and byName['TankOne Test Realm'].reserve == false)
        assert(byName['HealOne Test Realm'] and byName['HealOne Test Realm'].role == 'H' and byName['HealOne Test Realm'].reserve == false)
        assert(byName['DpsOne Test Realm'] and byName['DpsOne Test Realm'].role == 'D' and byName['DpsOne Test Realm'].reserve == false)
        assert(byName['FlexOne Test Realm'] and byName['FlexOne Test Realm'].role == nil and byName['FlexOne Test Realm'].reserve == false)
        assert(byName['ResOne Test Realm'] and byName['ResOne Test Realm'].role == 'D' and byName['ResOne Test Realm'].reserve == true)
        assert(byName['MaybeOne Test Realm'] == nil, 'maybe/tentative must NOT be auto-added')
        assert(byName['PendingOne Test Realm'] == nil, 'pending must NOT be auto-added')
        assert(byName['RejOne Test Realm'] == nil, 'rejected must NOT be auto-added')

        -- EnsureDefaultRotation places accepted in groups and reserve in bench
        local presets = st:EnsureDefaultRotation(target)
        assert(presets and #presets == 1)
        local p = presets[1]
        assert(#p.groups == 4)
        local inGroups, inBench = {}, {}
        for g = 1, #p.groups do
            for _, n in ipairs(p.groups[g]) do inGroups[n] = true end
        end
        for _, n in ipairs(p.bench) do inBench[n] = true end
        assert(inGroups['TankOne Test Realm'] and inGroups['HealOne Test Realm'] and inGroups['DpsOne Test Realm'])
        assert(inBench['ResOne Test Realm'])
        assert(not inGroups['MaybeOne Test Realm'] and not inBench['MaybeOne Test Realm'])

        -- Add role override for FlexOne and DpsOne
        p.roleOverrides = { ['FlexOne Test Realm'] = 'H', ['DpsOne Test Realm'] = 'D' }

        -- Simulate DpsOne unsubscribing and MaybeOne + PugOne joining the actual raid
        e.people['DpsOne Test Realm'] = nil
        e.statuses['DpsOne Test Realm'] = nil
        _IS_IN_RAID = true
        _RAID_MEMBERS = {
            { name = 'MaybeOne Test Realm', subgroup = 2, classFile = 'MAGE' },
            { name = 'PugOne Test Realm', subgroup = 3, classFile = 'PRIEST' },
        }

        local synced, info = st:SyncRotationFromRaid(ev:GetRotationTarget(key), 1)
        assert(synced == true and info and info.added == 2)

        -- Re-ensure prunes unsubscribed DpsOne, keeps raid members MaybeOne & PugOne
        local p2 = st:EnsureDefaultRotation(ev:GetRotationTarget(key))[1]
        local allAfter = {}
        for g = 1, #p2.groups do
            for _, n in ipairs(p2.groups[g]) do allAfter[n] = true end
        end
        for _, n in ipairs(p2.bench) do allAfter[n] = true end
        assert(not allAfter['DpsOne Test Realm'], 'unsubscribed non-raid member must be pruned immediately')
        assert(not (p2.roleOverrides and p2.roleOverrides['DpsOne Test Realm']), 'role override for pruned member must be cleaned')
        assert(allAfter['MaybeOne Test Realm'], 'maybe member currently in raid must be kept')
        assert(allAfter['PugOne Test Realm'], 'pug currently in raid must be kept')
        assert(allAfter['TankOne Test Realm'] and allAfter['ResOne Test Realm'])

        -- OpenRotationForTarget navigates to statics page
        assert(ev:OpenRotation(key) == true)
        assert(_LAST_SHOWN_PAGE == 'statics')

        -- Cancel cleans up stored event rotations and hides button
        assert(store.rotations[key] ~= nil)
        assert(ev:Cancel(key) == true)
        assert(store.rotations[key] == nil, 'cancelled event must clean stored rotations')
        assert(ev:GetRotationTarget(key) == nil, 'cancelled event must not return rotation target')
        ev:ShowEvent(key)
        assert(ui.rotationBtn:IsShown() == false, 'cancelled event must hide rotation button')

        -- Non-owner (even assistant) must NOT get rotation target or see button
        local ok2, key2 = ev:Create('Ast Test', 'Desc', GetServerTime() + 7200, 'raid', 20, '')
        assert(ok2 and key2)
        local e2 = store.owned[key2]
        e2.owner = 'Bob Test Realm'
        e2.assistants = { ['Alice Test Realm'] = true }
        assert(ev:GetRotationTarget(key2) == nil, 'assistant must not access rotation target in MVP')
        assert(ev:OpenRotation(key2) == false, 'assistant must not open rotation in MVP')
        ev:ShowEvent(key2)
        assert(ui.rotationBtn:IsShown() == false, 'assistant must not see rotation button in MVP')

        -- Regression: opening rotation while empty, then adding accepted/reserve signups
        -- must place accepted into groups and reserve into bench (not everyone on bench).
        local ok3, key3 = ev:Create('Late Signups', 'Desc', GetServerTime() + 7200, 'raid', 10, '')
        assert(ok3 and key3)
        local pEmpty = st:EnsureDefaultRotation(ev:GetRotationTarget(key3))[1]
        assert(#pEmpty.groups[1] == 0 and #pEmpty.bench == 0)
        local e3 = store.owned[key3]
        e3.people = {
            ['LateAcc1 Test Realm'] = 'tank',
            ['LateAcc2 Test Realm'] = 'healer',
            ['LateRes1 Test Realm'] = 'dps',
        }
        e3.statuses = {
            ['LateAcc1 Test Realm'] = 'accepted',
            ['LateAcc2 Test Realm'] = 'accepted',
            ['LateRes1 Test Realm'] = 'reserve',
        }
        local pFilled = st:EnsureDefaultRotation(ev:GetRotationTarget(key3))[1]
        assert(#pFilled.groups[1] == 2, 'late accepted signups must fill open group slots')
        assert(#pFilled.bench == 1 and pFilled.bench[1] == 'LateRes1 Test Realm', 'late reserve signup must go to bench')

        -- Smart /okr rot: nearest owned event & last opened rotation memory
        local ok4, key4 = ev:Create('Sooner Raid', 'Desc', GetServerTime() + 1800, 'raid', 20, '')
        assert(ok4 and key4)
        assert(ev:GetNearestOwnedEventKey() == key4, 'nearest owned raid event must win')

        assert(ev:OpenRotation(key3) == true)
        local last = st:GetLastRotationSource()
        assert(last and last.kind == 'event' and last.id == key3, 'opening event rotation must persist last source')

        _LAST_SHOWN_PAGE = nil
        assert(st:OpenSmartRotation() == true, 'smart rotation must reopen last active event')
        assert(_LAST_SHOWN_PAGE == 'statics')

        -- Cancelling last event falls back to next nearest owned event
        assert(ev:Cancel(key3) == true)
        assert(st:OpenSmartRotation() == true, 'smart rotation must fall back when last event is cancelled')
        local last2 = st:GetLastRotationSource()
        assert(last2 and last2.kind == 'event' and last2.id == key4)

        assert(st:OpenSmartRotation('event') == true)
        assert(st:OpenSmartRotation('static') == false, 'static mode must fail when player owns no static')

        -- Review gap 1: party pruning when IsInRaid() == false must keep all party1..party4 members
        -- and preserve syncedStatuses so re-signup as reserve moves them to bench.
        _IS_IN_RAID = false
        _RAID_MEMBERS = {}
        local origUnitName = UnitName
        UnitName = function(u)
            if u == 'party1' then return 'PartyOne', 'Test Realm' end
            if u == 'party2' then return 'PartyTwo', 'Test Realm' end
            if u == 'party3' then return 'PartyThree', 'Test Realm' end
            if u == 'party4' then return 'PartyFour', 'Test Realm' end
            return origUnitName(u)
        end
        local ok5, key5 = ev:Create('Party Keep', 'Desc', GetServerTime() + 7200, 'raid', 10, '')
        assert(ok5 and key5)
        local e5 = store.owned[key5]
        e5.people = {
            ['PartyOne Test Realm'] = 'dps',
            ['PartyTwo Test Realm'] = 'dps',
            ['PartyThree Test Realm'] = 'healer',
            ['PartyFour Test Realm'] = 'tank',
            ['LeavePal Test Realm'] = 'healer',
        }
        e5.statuses = {
            ['PartyOne Test Realm'] = 'accepted',
            ['PartyTwo Test Realm'] = 'accepted',
            ['PartyThree Test Realm'] = 'accepted',
            ['PartyFour Test Realm'] = 'accepted',
            ['LeavePal Test Realm'] = 'accepted',
        }
        st:EnsureDefaultRotation(ev:GetRotationTarget(key5))
        e5.people = {}
        e5.statuses = {}
        local pParty = st:EnsureDefaultRotation(ev:GetRotationTarget(key5))[1]
        local partyFound = {}
        local foundLeave = false
        for g = 1, #pParty.groups do
            for _, n in ipairs(pParty.groups[g]) do
                partyFound[n] = true
                if n == 'LeavePal Test Realm' then foundLeave = true end
            end
        end
        assert(partyFound['PartyOne Test Realm'] and partyFound['PartyTwo Test Realm']
            and partyFound['PartyThree Test Realm'] and partyFound['PartyFour Test Realm'],
            'all party1..party4 members must not be pruned when raid is disbanded')
        assert(foundLeave == false, 'unsubscribed non-party member must be pruned')
        assert(pParty.syncedStatuses and pParty.syncedStatuses['PartyOne Test Realm'] == 'accepted',
            'syncedStatuses must be preserved for unsubscribed member kept in party')
        -- Re-signup as reserve while still in party must move member to bench
        e5.people['PartyOne Test Realm'] = 'dps'
        e5.statuses['PartyOne Test Realm'] = 'reserve'
        local pPartyRes = st:EnsureDefaultRotation(ev:GetRotationTarget(key5))[1]
        local p1InBench = false
        for _, n in ipairs(pPartyRes.bench) do if n == 'PartyOne Test Realm' then p1InBench = true end end
        assert(p1InBench == true, 're-signup as reserve after staying in party must move to bench')
        UnitName = origUnitName

        -- Review gap 2: accepted <-> reserve status sync (without clobbering manual move when status unchanged)
        local ok6, key6 = ev:Create('Status Sync', 'Desc', GetServerTime() + 7200, 'raid', 10, '')
        assert(ok6 and key6)
        local e6 = store.owned[key6]
        e6.people = { ['SwapA Test Realm'] = 'tank', ['SwapB Test Realm'] = 'dps' }
        e6.statuses = { ['SwapA Test Realm'] = 'accepted', ['SwapB Test Realm'] = 'reserve' }
        local p6 = st:EnsureDefaultRotation(ev:GetRotationTarget(key6))[1]
        local function inGroup(preset, name)
            for g = 1, #preset.groups do
                for _, n in ipairs(preset.groups[g]) do if n == name then return true end end
            end
            return false
        end
        local function inBench(preset, name)
            for _, n in ipairs(preset.bench) do if n == name then return true end end
            return false
        end
        assert(inGroup(p6, 'SwapA Test Realm') and inBench(p6, 'SwapB Test Realm'))

        -- Status changes: SwapA accepted->reserve, SwapB reserve->accepted
        e6.statuses['SwapA Test Realm'] = 'reserve'
        e6.statuses['SwapB Test Realm'] = 'accepted'
        p6 = st:EnsureDefaultRotation(ev:GetRotationTarget(key6))[1]
        assert(inBench(p6, 'SwapA Test Realm') and not inGroup(p6, 'SwapA Test Realm'), 'accepted->reserve must move to bench')
        assert(inGroup(p6, 'SwapB Test Realm') and not inBench(p6, 'SwapB Test Realm'), 'reserve->accepted must move to open group')

        -- Manual move with unchanged status must NOT be reverted
        assert(st:MoveRotationEntry(ev:GetRotationTarget(key6), 1, 'group', 1, 1, 'bench'))
        p6 = st:EnsureDefaultRotation(ev:GetRotationTarget(key6))[1]
        assert(inBench(p6, 'SwapB Test Realm'), 'manual move with unchanged status must be preserved')

        -- Review gap 3: role change in event reflects when reopening rotation target
        e6.people['SwapB Test Realm'] = 'healer'
        local infoAfterRole = st:GetRotationMemberInfo(ev:GetRotationTarget(key6), 'SwapB Test Realm', 1)
        assert(infoAfterRole and infoAfterRole.role == 'H', 'updated event role must be reflected in rotation')

        -- Review gap 4: owner canJoin == true with staticToggle + rotationBtn both visible (no overlap)
        e6.staticOrigin = true
        e6.staticOnly = true
        ev:ShowEvent(key6)
        assert(ui.join:IsShown() == true, 'unsigned owner must have join shown')
        assert(ui.staticToggle:IsShown() == true, 'staticOrigin owner must have staticToggle shown')
        assert(ui.rotationBtn:IsShown() == true, 'owner must have rotationBtn shown')
        local function getRect(btn)
            local x = btn._x or (btn._points and btn._points[1] and btn._points[1][4])
            local y = btn._y or (btn._points and btn._points[1] and btn._points[1][5])
            local w = btn._w or btn:GetWidth()
            local h = btn._h or btn:GetHeight()
            return x, y, w, h
        end
        local function noOverlap(a, b, msg)
            local ax, ay, aw, ah = getRect(a)
            local bx, by, bw, bh = getRect(b)
            assert(ax and bx and aw and bw, msg .. ' (missing coords)')
            if ay and by and ah and bh then
                -- Y grows upward in WoW coordinates (negative offsets below TOPLEFT)
                local sepY = (ay - ah >= by) or (by - bh >= ay)
                local sepX = (ax + aw <= bx) or (bx + bw <= ax)
                assert(sepX or sepY, msg)
            else
                assert(ax + aw <= bx, msg)
            end
        end
        local rotX = getRect(ui.rotationBtn)
        assert(rotX and rotX >= ui.leaveBaseX, 'rotationBtn must not overflow left edge of details panel')
        noOverlap(ui.rotationBtn, ui.staticToggle, 'rotationBtn must not overlap staticToggle')
        if ui.staticSyncBtn and ui.staticSyncBtn:IsShown() then
            noOverlap(ui.rotationBtn, ui.staticSyncBtn, 'rotationBtn must not overlap staticSyncBtn')
            noOverlap(ui.staticToggle, ui.staticSyncBtn, 'staticToggle must not overlap staticSyncBtn')
            if ui.reannounce and ui.reannounce:IsShown() then
                noOverlap(ui.staticSyncBtn, ui.reannounce, 'staticSyncBtn must not overlap reannounce')
            end
        end
        if ui.reannounce and ui.reannounce:IsShown() then
            noOverlap(ui.staticToggle, ui.reannounce, 'staticToggle must not overlap reannounce')
        end
    """)
    print('Events boss rotation MVP checks passed')


if __name__ == '__main__':
    test_event_rotation_mvp()
