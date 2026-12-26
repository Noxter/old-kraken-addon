import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tests"))

from test_guild_statics import make_env
from test_events_edit import make_client


def test_build_event_seed_and_next_time():
    lua = make_env(player_name='Leader')
    res = lua.eval("""
        (function()
            date = os.date
            time = os.time
            local s = OldKraken.GuildStatics
            local static = {
                id = 'st-test-1',
                name = 'Гіджал Ср/Нд',
                rl = 'Leader',
                size = 20,
                style = 'progress',
                loot = 'MS > OS',
                days = {'Вт', 'Чт'},
                timeStart = '20:00',
                timeEnd = '23:00',
                open = true,
                needs = { T = 0, H = 0, D = 0 },
                desc = 'Фласки обовʼязкові',
                roster = {
                    { name = 'TankOne', classFile = 'WARRIOR', role = 'T' },
                    { name = 'HealOne', classFile = 'PRIEST', role = 'H' },
                    { name = 'DpsRes', classFile = 'MAGE', role = 'D', reserve = true },
                },
            }
            -- Monday 2026-12-21 12:00:00 local
            local refNow = os.time({ year = 2026, month = 12, day = 21, hour = 12, min = 0, sec = 0 })
            local seed = s:BuildEventSeed(static, refNow)
            assert(seed ~= nil, 'seed must exist')
            assert(seed.kind == 'raid', 'kind should be raid')
            assert(seed.size == 20, 'size should be 20')
            assert(seed.activity == 'hyjalsummit', 'default activity for 20 should be hyjalsummit')
            assert(seed.mainCount == 2, 'mainCount should be 2')
            assert(seed.reserveCount == 1, 'reserveCount should be 1')
            assert(#seed.roster == 3, 'roster should have 3 members')
            assert(seed.roster[1].role == 'tank' and seed.roster[1].status == 'accepted', 'tank mapped')
            assert(seed.roster[2].role == 'healer' and seed.roster[2].status == 'accepted', 'healer mapped')
            assert(seed.roster[3].role == 'dps' and seed.roster[3].status == 'reserve', 'reserve mapped')
            local dt = os.date('*t', seed.when)
            -- Tuesday Dec 22, 2026 20:00
            assert(dt.year == 2026 and dt.month == 12 and dt.day == 22 and dt.hour == 20 and dt.min == 0,
                'expected Tue Dec 22 20:00, got ' .. tostring(os.date('%Y-%m-%d %H:%M', seed.when)))
            assert(seed.description:find('Фласки', 1, true), 'desc preserved')
            assert(seed.description:find('MS > OS', 1, true), 'loot included')

            -- Also verify 10 -> barrowdeeps and 40 -> onyxia
            static.size = 10
            assert(s:BuildEventSeed(static, refNow).activity == 'barrowdeeps', '10 -> barrowdeeps')
            static.size = 40
            assert(s:BuildEventSeed(static, refNow).activity == 'onyxia', '40 -> onyxia')
            return true
        end)()
    """)
    assert res is True


def test_events_create_with_initial_roster_and_size_cap():
    lua = make_client('Leader', realm='Test Realm', guild='Guild')
    res = lua.eval("""
        (function()
            local now = GetServerTime()
            local roster = {
                { name = 'TankOne', role = 'tank', status = 'accepted' },
                { name = 'HealOne', role = 'healer', status = 'accepted' },
                { name = 'DpsOverflow', role = 'dps', status = 'accepted' },
                { name = 'DpsRes', role = 'dps', status = 'reserve' },
            }
            -- size = 2: 2 accepted fit in main, 3rd accepted should auto-demote to reserve
            local ok = OldKraken.GuildEvents:Create('Static Test', 'desc', now + 86400, 'raid', 2, 'barrowdeeps', roster)
            assert(ok == true, 'Create with initialRoster should succeed')
            local found
            for _, e in pairs(OldKraken.DB.events.guildCalendarV1['Test Realm\\001Guild\\001Leader'].owned) do
                if e.title == 'Static Test' then found = e end
            end
            assert(found ~= nil, 'event must be saved')
            assert(found.people['TankOne'] == 'tank' and found.statuses['TankOne'] == 'accepted', 'TankOne accepted')
            assert(found.people['HealOne'] == 'healer' and found.statuses['HealOne'] == 'accepted', 'HealOne accepted')
            assert(found.people['DpsOverflow'] == 'dps' and found.statuses['DpsOverflow'] == 'reserve', 'overflow demoted to reserve')
            assert(found.people['DpsRes'] == 'dps' and found.statuses['DpsRes'] == 'reserve', 'DpsRes reserve')
            local sent = OldKraken.Communication.sent
            local foundCvnew = false
            for i = 1, #sent do
                if sent[i].kind == 'CVNEW' then foundCvnew = true; break end
            end
            assert(foundCvnew, 'CVNEW packet must be sent')
            return true
        end)()
    """)
    assert res is True


def test_create_event_button_not_wiped_by_refresh_preview():
    ui_src = (ROOT / "GuildStaticsUI.lua").read_text(encoding="utf-8")
    locale_src = (ROOT / "Locale.lua").read_text(encoding="utf-8")
    assert "local createEventBtn = track(makeButton(scrollChild, 'primary', { rounded = true, height = 22 }))" in ui_src, (
        "createEventBtn must be parented to scrollChild and tracked so refreshPreview() does not destroy it"
    )
    assert "makeButton(previewCardHolder" not in ui_src, (
        "buttons must not be parented to previewCardHolder because refreshPreview() destroys all its children"
    )
    assert "createEventBtn:SetText(T('Додати в календар'))" in ui_src, (
        "createEventBtn label should be 'Додати в календар'"
    )
    assert '["Додати в календар"] = "Add to calendar"' in locale_src, (
        "Locale.lua must translate 'Додати в календар'"
    )


def test_static_only_event_enforcement_and_toggle():
    leader = make_client('Leader', realm='Test Realm', guild='Guild')
    res = leader.eval("""
        (function()
            local now = GetServerTime()
            local roster = {
                { name = 'TankOne', role = 'tank', status = 'accepted' },
                { name = 'HealOne', role = 'healer', status = 'accepted' },
            }
            local ok = OldKraken.GuildEvents:Create('Closed Static', 'desc', now + 86400, 'raid', 10, 'barrowdeeps', roster, true)
            assert(ok == true, 'Create closed static event must succeed')
            local key, ev
            for k, e in pairs(OldKraken.DB.events.guildCalendarV1['Test Realm\\001Guild\\001Leader'].owned) do
                if e.title == 'Closed Static' then key, ev = k, e end
            end
            assert(ev ~= nil, 'closed static event must be saved')
            assert(ev.staticOnly == true, 'staticOnly must be true')
            assert(ev.staticOrigin == true, 'staticOrigin must be true')

            local foundMeta = false
            for _, pkt in ipairs(OldKraken.Communication.sent) do
                if pkt.kind == 'CEVMETA' then
                    foundMeta = true
                    local fields = OldKraken.GroupFinder._unpackFields(pkt.payload, 7)
                    assert(fields and #fields == 7 and fields[7] == '1', 'CEVMETA must carry staticOnly=1 in field 7')
                end
            end
            assert(foundMeta, 'CEVMETA must be sent for staticOnly event')

            -- Outsider signup via CEVRSVP must be rejected while staticOnly == true
            local prevRev = ev.rev
            local csignPayload = OldKraken.GroupFinder._pack({'Leader', ev.id, 'dps', 9999999999, '001'})
            OldKraken.Communication.handlers['CEVRSVP']('Outsider', 's1', csignPayload)
            assert(ev.people['Outsider'] == nil, 'outsider must be rejected while staticOnly == true')
            assert(ev.rev == prevRev, 'rev must not bump on rejected outsider signup')

            -- Existing static member can update their role while staticOnly == true
            local memberPayload = OldKraken.GroupFinder._pack({'Leader', ev.id, 'dps', 9999999998, '101'})
            OldKraken.Communication.handlers['CEVRSVP']('TankOne', 's2', memberPayload)
            assert(ev.people['TankOne'] == 'dps', 'static member must still be allowed to update role')

            -- Non-owner cannot toggle staticOnly
            assert(ev.owner == 'Leader', 'owner check')

            -- Owner toggles open recruitment (staticOnly -> false)
            local revBeforeOpen = ev.rev
            assert(OldKraken.GuildEvents:SetStaticOnly(key, false) == true, 'SetStaticOnly(false) must succeed')
            assert(ev.staticOnly == nil, 'staticOnly must be cleared after opening recruitment')
            assert(ev.staticOrigin == true, 'staticOrigin must stay true so owner can re-lock')
            assert(ev.rev == revBeforeOpen + 1, 'rev must bump when opening recruitment')

            -- Outsider can now sign up
            local openPayload = OldKraken.GroupFinder._pack({'Leader', ev.id, 'dps', 9999999999, '001'})
            OldKraken.Communication.handlers['CEVRSVP']('Outsider', 's3', openPayload)
            assert(ev.people['Outsider'] == 'dps', 'outsider must be allowed once recruitment is opened')

            -- Owner can lock back to static
            assert(OldKraken.GuildEvents:SetStaticOnly(key, true) == true, 'SetStaticOnly(true) must succeed')
            assert(ev.staticOnly == true, 'staticOnly must be restored when re-locked')

            -- Another outsider is blocked again
            local blockedPayload = OldKraken.GroupFinder._pack({'Leader', ev.id, 'dps', 9999999999, '001'})
            OldKraken.Communication.handlers['CEVRSVP']('OutsiderTwo', 's4', blockedPayload)
            assert(ev.people['OutsiderTwo'] == nil, 'second outsider must be rejected after re-locking')
            return true
        end)()
    """)
    assert res is True


def test_static_only_client_sync_and_signup_block():
    leader = make_client('Leader', realm='Test Realm', guild='Guild')
    outsider = make_client('Outsider', realm='Test Realm', guild='Guild')
    outsider.execute("""
        OldKraken.GroupFinder.roleCapabilities = OldKraken.GroupFinder.roleCapabilities or {}
        OldKraken.GroupFinder.roleCapabilities['Outsider'] = { dps = true }
    """)
    res = leader.eval("""
        (function()
            local now = GetServerTime()
            local ok = OldKraken.GuildEvents:Create('Synced Static', 'desc', now + 86400, 'raid', 10, 'barrowdeeps', {
                { name = 'TankOne', role = 'tank', status = 'accepted' },
            }, true)
            assert(ok == true)
            return OldKraken.Communication.sent
        end)()
    """)
    cvnew_payload = None
    cevmeta_payload = None
    for idx in range(1, len(res) + 1):
        pkt = res[idx]
        if pkt["kind"] == "CVNEW":
            cvnew_payload = pkt["payload"]
        elif pkt["kind"] == "CEVMETA":
            cevmeta_payload = pkt["payload"]
    assert cvnew_payload is not None and cevmeta_payload is not None

    outsider.globals()._cvnew = cvnew_payload
    outsider.globals()._cevmeta = cevmeta_payload
    synced = outsider.eval("""
        (function()
            OldKraken.Communication.handlers['CVNEW']('Leader', 'm1', _cvnew)
            OldKraken.Communication.handlers['CEVMETA']('Leader', 'm2', _cevmeta)
            local key, ev
            for k, e in pairs(OldKraken.DB.events.guildCalendarV1['Test Realm\\001Guild\\001Outsider'].observed) do
                if e.title == 'Synced Static' then key, ev = k, e end
            end
            assert(ev ~= nil, 'outsider must observe event')
            assert(ev.staticOnly == true, 'outsider must receive staticOnly=true from CEVMETA')
            assert(OldKraken.GuildEvents:Signup(key, 'dps') == false, 'outsider Signup() must return false when staticOnly')
            assert(OldKraken.GuildEvents:SetStaticOnly(key, false) == false, 'non-owner SetStaticOnly() must return false')
            return true
        end)()
    """)
    assert synced is True

    # Now leader opens recruitment (true -> false) on a raid event with NO attendance/notes
    open_pkts = leader.eval("""
        (function()
            local key
            for k, e in pairs(OldKraken.DB.events.guildCalendarV1['Test Realm\\001Guild\\001Leader'].owned) do
                if e.title == 'Synced Static' then key = k end
            end
            assert(key ~= nil, 'leader event key must exist')
            OldKraken.Communication.sent = {}
            assert(OldKraken.GuildEvents:SetStaticOnly(key, false) == true, 'SetStaticOnly(false) must succeed')
            -- Trigger tick to flush dirty CEVENT and metaDirty/metaNotify CEVMETA
            for _, fn in ipairs(C_Timer.tickers) do fn() end
            return OldKraken.Communication.sent
        end)()
    """)
    cevent_payload = None
    open_meta_payload = None
    for idx in range(1, len(open_pkts) + 1):
        pkt = open_pkts[idx]
        if pkt["kind"] == "CEVENT":
            cevent_payload = pkt["payload"]
        elif pkt["kind"] == "CEVMETA":
            open_meta_payload = pkt["payload"]
    assert cevent_payload is not None, "CEVENT must be sent when opening recruitment"
    assert open_meta_payload is not None, "6-field CEVMETA must be sent when toggling staticOnly true -> false"

    outsider.globals()._open_cevent = cevent_payload
    outsider.globals()._open_meta = open_meta_payload
    reopened = outsider.eval("""
        (function()
            local fields = OldKraken.GroupFinder._unpackFields(_open_meta, 7)
            assert(fields and #fields == 6, 'reopened CEVMETA must use 6-field format')
            OldKraken.Communication.handlers['CEVENT']('Leader', 'm3', _open_cevent)
            OldKraken.Communication.handlers['CEVMETA']('Leader', 'm4', _open_meta)
            local key, ev
            for k, e in pairs(OldKraken.DB.events.guildCalendarV1['Test Realm\\001Guild\\001Outsider'].observed) do
                if e.title == 'Synced Static' then key, ev = k, e end
            end
            assert(ev ~= nil, 'outsider must still observe event')
            assert(ev.staticOnly == nil, 'outsider must see staticOnly cleared after reopening')
            assert(OldKraken.GuildEvents:Signup(key, 'dps') == true, 'outsider Signup() must succeed after reopening')
            return true
        end)()
    """)
    assert reopened is True


def test_add_missing_from_static_event():
    lua = make_client('Leader', realm='Test Realm', guild='Guild')
    res = lua.eval("""
        (function()
            local now = GetServerTime()
            local staticsById = {
                ['st-1'] = {
                    id = 'st-1',
                    name = 'Alpha Static',
                    rl = 'Leader',
                    size = 2,
                    roster = {
                        { name = 'TankOne', role = 'T' },
                        { name = 'HealOne', role = 'H' },
                        { name = 'NewMain', role = 'D' },
                        { name = 'NewRes', role = 'D', reserve = true },
                    },
                },
                ['st-2'] = {
                    id = 'st-2',
                    name = 'Beta Static',
                    rl = 'Leader',
                    size = 20,
                    roster = {
                        { name = 'BetaGuy', role = 'D' },
                    },
                },
            }
            OldKraken.GuildStatics = {
                GetStatic = function(_, id) return staticsById[id] end,
                ListStatics = function(_) return { staticsById['st-1'], staticsById['st-2'] } end,
                BuildEventSeed = function(_, s)
                    local map = { T = 'tank', H = 'healer', D = 'dps' }
                    local roster = {}
                    for _, m in ipairs(s.roster or {}) do
                        roster[#roster + 1] = {
                            name = m.name,
                            role = map[m.role] or 'dps',
                            status = m.reserve and 'reserve' or 'accepted',
                        }
                    end
                    return { staticId = s.id, roster = roster }
                end,
            }

            -- 1. Linked event (sourceStaticId = 'st-1')
            local initial = {
                { name = 'TankOne', role = 'tank', status = 'accepted' },
                { name = 'HealOne', role = 'healer', status = 'accepted' },
            }
            local ok, key = OldKraken.GuildEvents:Create('Static Raid', 'desc', now + 86400, 'raid', 2, 'barrowdeeps', initial, true, 'st-1')
            assert(ok == true and key, 'Create must succeed')
            local ev = OldKraken.DB.events.guildCalendarV1['Test Realm\\001Guild\\001Leader'].owned[key]
            assert(ev.sourceStaticId == 'st-1', 'sourceStaticId must be stored locally')
            -- Reject HealOne manually to verify sync does not overwrite existing rejection
            ev.statuses['HealOne'] = 'rejected'
            local revBefore = ev.rev

            local syncOk, added, sName = OldKraken.GuildEvents:AddMissingFromStatic(key)
            assert(syncOk == true, 'AddMissingFromStatic must succeed')
            assert(added == 2, 'expected 2 missing members added, got ' .. tostring(added))
            assert(sName == 'Alpha Static', 'expected static name returned')
            assert(ev.rev == revBefore + 1, 'rev must increment when members are added')
            assert(ev.people['NewMain'] == 'dps' and ev.statuses['NewMain'] == 'accepted', 'NewMain added as accepted since HealOne is rejected')
            assert(ev.people['NewRes'] == 'dps' and ev.statuses['NewRes'] == 'reserve', 'NewRes added as reserve')
            assert(ev.statuses['HealOne'] == 'rejected', 'existing rejection must not be overwritten')

            -- 2. Calling again with no new members is a no-op
            local revAfter = ev.rev
            local noopOk, noopAdded = OldKraken.GuildEvents:AddMissingFromStatic(key)
            assert(noopOk == true and noopAdded == 0, 'second sync must add 0')
            assert(ev.rev == revAfter, 'rev must not increment when nothing added')

            -- 3. Multi-static event without sourceStaticId asks to choose static
            local ok2, key2 = OldKraken.GuildEvents:Create('Legacy Static', 'desc', now + 86400, 'raid', 20, 'hyjalsummit', initial, true)
            assert(ok2 == true and key2, 'Create legacy staticOnly must succeed')
            local multiOk, multiErr = OldKraken.GuildEvents:AddMissingFromStatic(key2)
            assert(multiOk == false and multiErr == 'choose_static', 'expected choose_static when multiple owned statics exist')
            local pickOk, pickAdded = OldKraken.GuildEvents:AddMissingFromStatic(key2, 'st-2')
            assert(pickOk == true and pickAdded == 1, 'explicit staticId must add BetaGuy')
            local ev2 = OldKraken.DB.events.guildCalendarV1['Test Realm\\001Guild\\001Leader'].owned[key2]
            assert(ev2.sourceStaticId == 'st-2', 'chosen staticId must be saved locally')
            assert(ev2.people['BetaGuy'] == 'dps', 'BetaGuy must be added')

            -- 3b. Selecting a static whose roster is empty or already synced still saves sourceStaticId without bumping rev
            staticsById['st-empty'] = {
                id = 'st-empty',
                name = 'Empty Static',
                rl = 'Leader',
                size = 20,
                roster = {},
            }
            local ok3, key3 = OldKraken.GuildEvents:Create('Empty Link', 'desc', now + 86400, 'raid', 20, 'hyjalsummit', initial, true)
            assert(ok3 == true and key3, 'Create empty link event must succeed')
            local ev3 = OldKraken.DB.events.guildCalendarV1['Test Realm\\001Guild\\001Leader'].owned[key3]
            local rev3 = ev3.rev
            local eOk, eAdded = OldKraken.GuildEvents:AddMissingFromStatic(key3, 'st-empty')
            assert(eOk == true and eAdded == 0, 'empty static sync must succeed with 0 added')
            assert(ev3.sourceStaticId == 'st-empty', 'sourceStaticId must be persisted even when roster is empty')
            assert(ev3.rev == rev3, 'rev must not bump when roster is empty')

            staticsById['st-same'] = {
                id = 'st-same',
                name = 'Already Synced',
                rl = 'Leader',
                size = 20,
                roster = {
                    { name = 'TankOne', role = 'T' },
                    { name = 'HealOne', role = 'H' },
                },
            }
            local ok4, key4 = OldKraken.GuildEvents:Create('Same Link', 'desc', now + 86400, 'raid', 20, 'hyjalsummit', initial, true)
            assert(ok4 == true and key4, 'Create same link event must succeed')
            local ev4 = OldKraken.DB.events.guildCalendarV1['Test Realm\\001Guild\\001Leader'].owned[key4]
            local rev4 = ev4.rev
            local sOk, sAdded = OldKraken.GuildEvents:AddMissingFromStatic(key4, 'st-same')
            assert(sOk == true and sAdded == 0, 'already-synced static must succeed with 0 added')
            assert(ev4.sourceStaticId == 'st-same', 'sourceStaticId must be persisted even when 0 members added')
            assert(ev4.rev == rev4, 'rev must not bump when 0 members added')

            -- 4. Non-staticOnly event rejects sync
            assert(OldKraken.GuildEvents:SetStaticOnly(key, false) == true, 'SetStaticOnly(false) must succeed')
            local openOk, openErr = OldKraken.GuildEvents:AddMissingFromStatic(key)
            assert(openOk == false and openErr == 'not_static_only', 'open event must reject static sync')

            return true
        end)()
    """)
    assert res is True


def test_add_missing_from_static_locale_and_ui_strings():
    locale_src = (ROOT / "Locale.lua").read_text(encoding="utf-8")
    events_src = (ROOT / "GuildEvents.lua").read_text(encoding="utf-8")
    assert '["+ Із статика"] = "+ From static"' in locale_src
    assert '["Підтягнути зі статика"] = "Sync from static"' in locale_src
    assert "f.staticSyncBtn" in events_src
    assert "OldKrakenEventsStaticSyncMenu" in events_src


if __name__ == "__main__":
    test_build_event_seed_and_next_time()
    test_events_create_with_initial_roster_and_size_cap()
    test_create_event_button_not_wiped_by_refresh_preview()
    test_static_only_event_enforcement_and_toggle()
    test_static_only_client_sync_and_signup_block()
    test_add_missing_from_static_event()
    test_add_missing_from_static_locale_and_ui_strings()
    print("Static -> Event seed and creation checks passed")
