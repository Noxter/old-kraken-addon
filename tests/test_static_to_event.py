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


if __name__ == "__main__":
    test_build_event_seed_and_next_time()
    test_events_create_with_initial_roster_and_size_cap()
    test_create_event_button_not_wiped_by_refresh_preview()
    print("Static -> Event seed and creation checks passed")
