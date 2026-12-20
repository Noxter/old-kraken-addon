from pathlib import Path
import runpy

ROOT = Path(__file__).resolve().parents[1]
make_client = runpy.run_path(str(ROOT / 'tests/test_events_reannounce.py'))['make_client']


def test_reminder_window_statuses_throttle_and_dedup():
    now = 1700000000
    lua = make_client('Alice', [('Alice', True)], now_ts=now)
    lua.execute(
        """
_fired = {}
OldKraken:On('GUILD_EVENTS_REMINDER', function(key, event, mins, status)
    table.insert(_fired, {key=key, when=event.when, mins=mins, status=status})
end)
assert(#C_Timer.tickers >= 1, 'runEventsTick ticker expected')
_tick = C_Timer.tickers[#C_Timer.tickers]

local ev = OldKraken.GuildEvents
local function make(title, offset, role)
    local ok = ev:Create(title, 'Desc', now + offset, 'raid', 10, 'ubrs', nil, role)
    assert(ok, 'failed to create ' .. title)
    local stored = OldKraken.DB.events.guildCalendarV1['Test Realm\\001Guild\\001Alice'].owned
    for k, e in pairs(stored) do
        if e.title == title then
            e.people = e.people or {}
            e.statuses = e.statuses or {}
            e.people['Alice'] = role
            e.statuses['Alice'] = 'accepted'
            return k, e
        end
    end
    error('event not found: ' .. title)
end

k_accepted, e_accepted = make('AcceptedIn', 900, 'dps')
k_reserve, e_reserve = make('ReserveIn', 60, 'healer')
e_reserve.statuses['Alice'] = 'reserve'

k_far, e_far = make('TooFar', 901, 'dps')
k_past, e_past = make('Past', 10, 'dps')
e_past.when = now

k_cancel, e_cancel = make('Cancelled', 300, 'dps')
e_cancel.cancelled = true

k_pending, e_pending = make('Pending', 300, 'dps')
e_pending.statuses['Alice'] = 'pending'

k_rejected, e_rejected = make('Rejected', 300, 'dps')
e_rejected.statuses['Alice'] = 'rejected'

k_unsigned, e_unsigned = make('Unsigned', 300, 'dps')
e_unsigned.people['Alice'] = nil
e_unsigned.statuses['Alice'] = nil

_tick()
"""
    )
    fired = {row['key']: dict(row) for row in lua.globals()._fired.values()}
    k_accepted = lua.globals().k_accepted
    k_reserve = lua.globals().k_reserve
    k_far = lua.globals().k_far
    assert set(fired.keys()) == {k_accepted, k_reserve}, f'unexpected fired keys: {fired}'
    assert fired[k_accepted]['mins'] == 15 and fired[k_accepted]['status'] == 'accepted'
    assert fired[k_reserve]['mins'] == 1 and fired[k_reserve]['status'] == 'reserve'

    # Throttled within 30s: even when TooFar enters the window, check does not run yet
    lua.execute("now = now + 10; _t = _t + 29; _tick()")
    assert len(lua.globals()._fired) == 2

    # After 30s: TooFar (now at 891s) fires; AcceptedIn and ReserveIn stay deduplicated
    lua.execute("_t = _t + 1; _tick()")
    fired_after = sorted(row['key'] for row in lua.globals()._fired.values())
    assert fired_after == sorted([k_accepted, k_reserve, k_far]), fired_after

    # Rescheduled event (when changes) fires again after next throttle window
    lua.execute("e_accepted.when = now + 600; _t = _t + 30; _tick()")
    accepted_fires = [dict(r) for r in lua.globals()._fired.values() if r['key'] == k_accepted]
    assert len(accepted_fires) == 2
    assert accepted_fires[1]['mins'] == 10

    # Expired event pruning clears remindedEvents dedup key for that key:when
    lua.execute(
        """
local prev_when = e_reserve.when
now = prev_when + 172801
_t = _t + 30
_tick()
local stored = OldKraken.DB.events.guildCalendarV1['Test Realm\\001Guild\\001Alice'].owned
assert(stored[k_reserve] == nil, 'expired event must be pruned')
"""
    )
    assert len(lua.globals()._fired) == 4


def test_reminder_ui_no_duplicate_chat_and_invalid_event_fields():
    lua = runpy.run_path(str(ROOT / 'tests/test_ui_smoke.py'))['lua']
    lua.execute(
        r"""
local prints = {}
OldKraken.Print = function(_, msg) table.insert(prints, msg) end
OldKraken.DB = OldKraken.DB or {settings = {}}
OldKraken.DB.settings = OldKraken.DB.settings or {}
if OldKraken.GuildEvents then
    OldKraken.GuildEvents.AlertsEnabled = function()
        return OldKraken.DB.settings.guildEventNotifications ~= false
    end
end
local alert
for _, frame in ipairs(createdFrames) do if rawget(frame, 'alertCaption') then alert = frame end end
assert(alert, 'alert frame expected')

-- 1) Disabled setting suppresses both chat and banner
OldKraken.DB.settings.guildEventNotifications = false
alert:Hide()
OldKraken.listeners.GUILD_EVENTS_REMINDER('k1', {title='MC', owner='Lead', when=1700000900}, 15, 'accepted')
assert(#prints == 0 and not alert:IsShown())

-- 2) Enabled with smartNotifications suppressing banner (in combat): exactly ONE chat message
OldKraken.DB.settings.guildEventNotifications = true
OldKraken.DB.settings.smartNotifications = true
InCombatLockdown = function() return true end
alert:Hide()
OldKraken.listeners.GUILD_EVENTS_REMINDER('k2', {title='BWL', owner='Lead', when=1700000900}, 12, 'reserve')
assert(#prints == 1, 'expected exactly 1 chat message when banner is suppressed, got ' .. tostring(#prints))
assert(prints[1]:find('BWL', 1, true) and prints[1]:find('Резерв', 1, true))
assert(not alert:IsShown())

-- 3) Banner shown normally when out of combat
InCombatLockdown = function() return false end
prints = {}
OldKraken.listeners.GUILD_EVENTS_REMINDER('k3', {title='AQ', owner='Lead', when=1700000900}, 10, 'accepted')
assert(#prints == 1 and alert:IsShown())
assert(alert.alertTitle.text:find('AQ', 1, true))
assert(alert.alertSubtitle.text:find('Lead', 1, true))

-- 4) Invalid/missing event.when and event.owner do not crash or call date(nil)
prints = {}
local dateCalled = false
local oldDate = date
date = function(...) dateCalled = true; return oldDate(...) end
OldKraken.listeners.GUILD_EVENTS_REMINDER('k4', {title='Ony', owner='', when='bad'}, 5, 'accepted')
assert(not dateCalled, 'date() must not be called with invalid event.when')
assert(#prints == 1 and not prints[1]:find('()', 1, true))
assert(alert:IsShown() and alert.alertSubtitle.text == '')

-- 5) Missing event.when (nil) and non-string owner (number)
prints = {}
OldKraken.listeners.GUILD_EVENTS_REMINDER('k5', {title='ZG', owner=123}, 8, 'accepted')
assert(not dateCalled, 'date() must not be called with missing event.when')
assert(#prints == 1 and not prints[1]:find('()', 1, true))
assert(alert:IsShown() and alert.alertSubtitle.text == '')

-- 6) Reserve status with missing/invalid when and empty owner must have no dangling separator
prints = {}
OldKraken.listeners.GUILD_EVENTS_REMINDER('k6', {title='AQ20', owner='', when=nil}, 4, 'reserve')
assert(not dateCalled, 'date() must not be called with nil event.when')
assert(#prints == 1 and prints[1]:find('Резерв', 1, true) and not prints[1]:find('()', 1, true))
assert(alert:IsShown() and alert.alertSubtitle.text == 'Резерв', 'unexpected reserve subtitle: ' .. tostring(alert.alertSubtitle.text))
date = oldDate
"""
    )


if __name__ == '__main__':
    test_reminder_window_statuses_throttle_and_dedup()
    test_reminder_ui_no_duplicate_chat_and_invalid_event_fields()
    print('PASS test_events_reminders.py')
