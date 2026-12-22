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


if __name__ == "__main__":
    test_build_event_seed_and_next_time()
    test_events_create_with_initial_roster_and_size_cap()
    test_create_event_button_not_wiped_by_refresh_preview()
    test_static_only_event_enforcement_and_toggle()
    test_static_only_client_sync_and_signup_block()
    print("Static -> Event seed and creation checks passed")
