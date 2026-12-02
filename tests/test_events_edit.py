from pathlib import Path
from lupa.lua51 import LuaRuntime

ROOT = Path(__file__).resolve().parents[1]


def make_client(name, realm='Test Realm', guild='Guild'):
    lua = LuaRuntime(unpack_returned_tuples=True)
    lua.globals()._char_name = name
    lua.globals()._realm_name = realm
    lua.globals()._guild_name = guild
    lua.execute(r"""
OldKraken = {
    name = 'OldKraken',
    DB = {events = {}, settings = {language = 'ukUA'}},
    _listeners = {},
    Communication = {handlers = {}, sent = {}, queue = {}},
    GroupFinder = {},
    UIStyle = {
        Colors = {brandGold={0.88,0.69,0.32,1}, mutedText={0.63,0.67,0.73}, text={0.93,0.94,0.96}, danger={1,0.48,0.43,1}, success={0.41,0.86,0.55,1}, neutral={0.63,0.67,0.73,1}, divider={0.20,0.23,0.29,0.85}, button={0.1,0.1,0.1,1}, buttonEdge={0.2,0.2,0.2,1}, primaryButton={0.2,0.3,0.5,1}, primaryButtonEdge={0.4,0.5,0.8,1}},
        Window=function() end, Button=function() end, Dropdown=function() end, Panel=function() end, Input=function() end, Font=function() end, ScrollBar=function() end,
        Chip=function(parent, text)
            local c=CreateFrame('Button', nil, parent)
            c.SetActive=function(self,v) self.active=v end
            c.SetDotColor=function(self,k) self.dot=k end
            return c
        end,
        SegmentedTabs=function(parent, defs, onSelect)
            local bar = CreateFrame('Frame', nil, parent)
            bar.tabs = {}
            for _, def in ipairs(defs) do
                local btn = CreateFrame('Button', nil, bar)
                btn:SetScript('OnClick', function() onSelect(def.key) end)
                bar.tabs[def.key] = btn
            end
            function bar:SetActive(k) self.activeKey = k end
            return bar
        end,
    },
}
StaticPopupDialogs = {}
UISpecialFrames = {}
UIParent = {}
RAID_CLASS_COLORS = {WARRIOR={colorStr='ffc79c6e'}}
C_Timer = {After=function(_, fn) fn() end, tickers={}, NewTicker=function(_, fn) table.insert(C_Timer.tickers, fn) end}
function OldKraken:On(n, cb) self._listeners[n]=self._listeners[n] or {}; table.insert(self._listeners[n], cb) end
function OldKraken:Fire(n, ...) for _, cb in ipairs(self._listeners[n] or {}) do cb(...) end end
function OldKraken:Print() end
function OldKraken:PrintError() end
function OldKraken.Communication:RegisterHandler(kind, cb) self.handlers[kind] = cb end
function OldKraken.Communication:SendProtocol(kind, payload)
    table.insert(self.sent, {kind=kind, payload=payload})
    return true
end
function OldKraken.GroupFinder._pack(fields)
    local out = {}
    for _, v in ipairs(fields) do v = tostring(v); out[#out+1] = #v .. ':' .. v end
    return table.concat(out)
end
function OldKraken.GroupFinder._unpackFields(payload, maxFields)
    if type(payload) ~= 'string' or #payload > 2560 then return nil end
    local fields, pos = {}, 1
    while pos <= #payload do
        if #fields >= maxFields then return nil end
        local first, last, sz = payload:find('(%d+):', pos)
        if first ~= pos or not last then return nil end
        sz = tonumber(sz); pos = last + 1
        if sz > #payload - pos + 1 then return nil end
        fields[#fields+1] = payload:sub(pos, pos + sz - 1)
        pos = pos + sz
    end
    return fields
end
function OldKraken.GroupFinder:GetGameRoles() return {tank=true, healer=true, dps=true} end
function OldKraken.GroupFinder:CanPerformRole() return true end
function UnitName() return _char_name, nil end
function GetGuildInfo() return _guild_name end
function GetRealmName() return _realm_name end
now = 1700000000
_t = 100
date = os.date
time = os.time
function GetServerTime() return now end
function GetTime() return _t end
function IsInGuild() return true end
function GetNumGuildMembers() return 0 end
function GetGuildRosterInfo() end
function UIDropDownMenu_SetText(f, t) if f then f.text = t end end
function UIDropDownMenu_SetWidth() end
function UIDropDownMenu_JustifyText() end
function UIDropDownMenu_Initialize(f, fn) if f then f.init = fn end end
function UIDropDownMenu_CreateInfo() return {} end
function UIDropDownMenu_AddButton() end

local methods = {}
function methods:SetText(v) self.text = v or '' end
function methods:GetText() return self.text or '' end
function methods:SetSize(w, h) self.width, self.height = w, h end
function methods:SetWidth(w) self.width = w end
function methods:SetHeight(h) self.height = h end
function methods:SetPoint(...) self.points = self.points or {}; table.insert(self.points, {...}) end
function methods:ClearAllPoints() self.points = {} end
function methods:SetScript(ev, fn) self.scripts[ev] = fn end
function methods:HookScript(ev, fn) self.hooks[ev] = fn end
function methods:Show() self.shown = true end
function methods:Hide() self.shown = false end
function methods:SetShown(v) self.shown = not not v end
function methods:IsShown() return self.shown == true end
function methods:Enable() self.enabled = true end
function methods:Disable() self.enabled = false end
function methods:SetEnabled(v) self.enabled = not not v end
function methods:GetFrameLevel() return 1 end
function methods:GetStringHeight() return 18 end
function methods:CreateFontString() return CreateFrame('FontString') end
function methods:CreateTexture() return CreateFrame('Texture') end
local meta = {__index = function(_, k)
    if k == 'tabBar' or k == 'TitleText' or k == 'CloseButton' then return nil end
    return methods[k] or function() end
end}
createdFrames = {}
function CreateFrame(kind, name, parent, template)
    local f = setmetatable({scripts={}, hooks={}, points={}, kind=kind, parent=parent, template=template}, meta)
    if name then _G[name] = f end
    createdFrames[#createdFrames+1] = f
    return f
end
""")
    lua.execute((ROOT / 'Locale.lua').read_text(encoding='utf-8'))
    lua.execute((ROOT / 'ActivityCatalog.lua').read_text(encoding='utf-8'))
    lua.execute((ROOT / 'GuildEvents.lua').read_text(encoding='utf-8'))
    lua.execute("""
        for _, f in ipairs(createdFrames) do
            if f.scripts and f.scripts.OnEvent then
                f.scripts.OnEvent(f, 'PLAYER_LOGIN')
                f.scripts.OnEvent(f, 'GUILD_ROSTER_UPDATE')
            end
        end
    """)
    return lua


def test_edit_event_metadata_preserves_signups_and_syncs():
    alice = make_client('Alice')
    bob = make_client('Bob')

    alice.execute("""
        local ev = OldKraken.GuildEvents
        assert(ev:Create('Old Raid', 'Initial desc', now + 7200, 'raid', 10, 'ubrs'))
        local stored = OldKraken.DB.events.guildCalendarV1['Test Realm\\001Guild\\001Alice']
        for k, v in pairs(stored.owned) do _key = k; _ev = v end
        assert(_ev.rev == 1)
        assert(ev:CanEditEvent(_key) == true)
        assert(ev:CanEditDescription(_key) == true)
        assert(ev:CanManageSignups(_key) == true)

        -- Add signups (Bob accepted, Carol pending, Alice accepted)
        assert(ev:Signup(_key, 'tank'))
        OldKraken.Communication.handlers.CEVRSVP('Bob', nil, OldKraken.GroupFinder._pack({'Alice', _ev.id, 'healer', 100}))
        OldKraken.Communication.handlers.CEVRSVP('Carol', nil, OldKraken.GroupFinder._pack({'Alice', _ev.id, 'dps', 101}))
        assert(ev:Decide(_key, 'Bob', 'accepted'))
        assert(_ev.statuses.Alice == 'accepted' and _ev.statuses.Bob == 'accepted' and _ev.statuses.Carol == 'pending')
        assert(_ev.versions.Bob == 100 and _ev.versions.Carol == 101)
        local revBeforeEdit = _ev.rev

        -- Reject size < acceptedCount (2 accepted -> size=1 must fail)
        assert(ev:Edit(_key, 'New Raid', 'Updated desc', now + 10800, 'raid', 1, 'ubrs') == false)
        assert(_ev.title == 'Old Raid' and _ev.rev == revBeforeEdit)

        -- Reject invalid time (in the past)
        assert(ev:Edit(_key, 'New Raid', 'Updated desc', now - 10, 'raid', 10, 'ubrs') == false)
        assert(_ev.rev == revBeforeEdit)

        -- Flush initial CVNEW so Edit() emits CEVENT
        for _, fn in ipairs(C_Timer.tickers) do fn() end
        -- Valid edit across all allowed metadata fields (size=2 equals acceptedCount -> allowed)
        OldKraken.Communication.sent = {}
        assert(ev:Edit(_key, 'Updated UBRS', 'Bring fire resist', now + 14400, 'dungeon', 5, 'lbrs'))
        assert(_ev.title == 'Updated UBRS')
        assert(_ev.description == 'Bring fire resist')
        assert(_ev.when == now + 14400)
        assert(_ev.kind == 'dungeon' and _ev.size == 5 and _ev.activity == 'lbrs')
        assert(_ev.rev == revBeforeEdit + 1)

        -- Signups, roles, statuses, and versions must remain intact
        assert(_ev.people.Alice == 'tank' and _ev.statuses.Alice == 'accepted')
        assert(_ev.people.Bob == 'healer' and _ev.statuses.Bob == 'accepted' and _ev.versions.Bob == 100)
        assert(_ev.people.Carol == 'dps' and _ev.statuses.Carol == 'pending' and _ev.versions.Carol == 101)
    """)

    # Pump CEVENT to Bob and verify Bob sees edited metadata + intact signups
    alice.execute("""
        _t = _t + 30
        for _, fn in ipairs(C_Timer.tickers) do fn() end
    """)
    sent_cevent = alice.eval("(function() for i=#OldKraken.Communication.sent,1,-1 do if OldKraken.Communication.sent[i].kind=='CEVENT' then return OldKraken.Communication.sent[i].payload end end end)()")
    assert sent_cevent is not None
    bob.globals()._payload = sent_cevent
    bob.execute("""
        OldKraken.Communication.handlers.CEVENT('Alice', nil, _payload)
        local stored = OldKraken.DB.events.guildCalendarV1['Test Realm\\001Guild\\001Bob']
        local seen
        for _, v in pairs(stored.observed) do seen = v end
        assert(seen ~= nil)
        assert(seen.title == 'Updated UBRS' and seen.description == 'Bring fire resist')
        assert(seen.kind == 'dungeon' and seen.size == 5 and seen.activity == 'lbrs')
        assert(seen.statuses.Bob == 'accepted' and seen.statuses.Carol == 'pending')
        -- Non-owner cannot edit
        local ev = OldKraken.GuildEvents
        local bobKey = 'Alice\\001' .. seen.id
        assert(ev:CanEditEvent(bobKey) == false)
        assert(ev:Edit(bobKey, 'Hijack', '', now + 14400, 'dungeon', 5, 'lbrs') == false)
    """)


def test_ui_edit_preserves_concurrent_signup_and_guards():
    alice = make_client('Alice')
    alice.execute("""
        local ev = OldKraken.GuildEvents
        assert(ev:Create('Raid A', 'Desc A', now + 7200, 'raid', 10, 'ubrs'))
        local stored = OldKraken.DB.events.guildCalendarV1['Test Realm\\001Guild\\001Alice']
        for k, v in pairs(stored.owned) do _key = k; _ev = v end

        ev:Show()
        ev:ShowEvent(_key)
        local w = OldKrakenEventsFrame
        assert(w.edit and w.edit:IsShown(), 'Edit button must be shown for owner')
        assert(w:OpenEdit(_key) == true)
        assert(w.creationMode == true)
        assert(w.title:GetText() == 'Raid A' and w.description:GetText() == 'Desc A')
        assert(w.submit:GetText() == 'Зберегти зміни')

        -- Simulate a new signup arriving via CEVRSVP WHILE the edit form is open
        OldKraken.Communication.handlers.CEVRSVP('Bob', nil, OldKraken.GroupFinder._pack({'Alice', _ev.id, 'dps', 55}))
        assert(_ev.people.Bob == 'dps' and _ev.statuses.Bob == 'pending' and _ev.versions.Bob == 55)

        -- Owner changes title and description in UI and submits
        w.title:SetText('Raid A Edited')
        w.description:SetText('New desc')
        w.submit.scripts.OnClick(w.submit)

        assert(w.creationMode == false)
        assert(_ev.title == 'Raid A Edited' and _ev.description == 'New desc')
        assert(_ev.people.Bob == 'dps' and _ev.statuses.Bob == 'pending' and _ev.versions.Bob == 55,
            'Concurrent signup arriving while editor was open must not be overwritten')

        -- Switching tabs via SegmentedTabs after OpenEdit must clear editingKey and reset submit button
        assert(w:OpenEdit(_key) == true)
        assert(w.submit:GetText() == 'Зберегти зміни')
        w.eventsTab.scripts.OnClick(w.eventsTab)
        assert(w.creationMode == false)
        w.createTab.scripts.OnClick(w.createTab)
        assert(w.creationMode == true and w.submit:GetText() == 'Створити івент', 'tab switch must reset edit mode')
        local dt = date('*t', now + 86400)
        w.SetDate(dt.day, dt.month, dt.year)
        w.title:SetText('Brand New Event')
        w.submit.scripts.OnClick(w.submit)
        assert(_ev.title == 'Raid A Edited', 'edited event must not be overwritten after tab switch')

        -- Cancel edit -> switch to create -> Submit creates new event without touching edited event
        assert(w:OpenEdit(_key) == true)
        w.title:SetText('Cancelled Edit Title')
        w.cancelCreate.scripts.OnClick(w.cancelCreate)
        assert(w.creationMode == false)
        w.createTab.scripts.OnClick(w.createTab)
        assert(w.creationMode == true and w.submit:GetText() == 'Створити івент' and w.announceGuild:IsShown())
        w.SetDate(dt.day, dt.month, dt.year)
        w.title:SetText('Brand New Event 2')
        w.submit.scripts.OnClick(w.submit)
        assert(_ev.title == 'Raid A Edited', 'cancelled edit must not overwrite original event')
        local ownedCount = 0
        for _ in pairs(stored.owned) do ownedCount = ownedCount + 1 end
        assert(ownedCount == 3, 'expected 3 distinct owned events (1 edited + 2 newly created), got ' .. ownedCount)

        -- Encode > 2560 B rollback guard on Edit()
        local longDesc = string.rep('A', 400)
        for i = 1, 100 do
            _ev.people['LongGuildMemberName' .. i] = 'dps'
            _ev.statuses['LongGuildMemberName' .. i] = 'pending'
        end
        local revBeforeOverflow = _ev.rev
        assert(ev:Edit(_key, 'Overflow Title', longDesc, now + 10800, 'dungeon', 15, 'lbrs') == false)
        assert(_ev.title == 'Raid A Edited' and _ev.description == 'New desc' and _ev.rev == revBeforeOverflow,
            'Edit must roll back all metadata fields and rev when encoded payload exceeds 2560 B')

        -- Max rev guard (2147483647)
        _ev.rev = 2147483647
        assert(ev:Edit(_key, 'Too high rev', 'x', now + 7200, 'raid', 10, 'ubrs') == false)
        assert(_ev.title == 'Raid A Edited' and _ev.rev == 2147483647)

        -- Cancelled event cannot be edited
        _ev.rev = 10
        assert(ev:Cancel(_key) == true)
        assert(ev:CanEditEvent(_key) == false)
        assert(ev:Edit(_key, 'After cancel', 'x', now + 7200, 'raid', 10, 'ubrs') == false)
        assert(w:OpenEdit(_key) == false)
    """)


if __name__ == '__main__':
    test_edit_event_metadata_preserves_signups_and_syncs()
    test_ui_edit_preserves_concurrent_signup_and_guards()
    print('GuildEvents edit checks passed')
