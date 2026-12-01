from pathlib import Path
from lupa.lua51 import LuaRuntime

ROOT = Path(__file__).resolve().parents[1]


def make_client(name, roster_state, realm='Test Realm', guild='Guild', initial_events=None):
    lua = LuaRuntime(unpack_returned_tuples=True)
    lua.globals()._char_name = name
    lua.globals()._realm_name = realm
    lua.globals()._guild_name = guild
    lua.globals()._py_roster = lua.table_from([lua.table_from([n, o]) for n, o in roster_state])
    lua.globals()._initial_events = _to_lua(lua, initial_events) if initial_events is not None else None
    lua.execute(r"""
OldKraken = {
    name = 'OldKraken',
    DB = {events = _initial_events or {}, settings = {language = 'ukUA'}},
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
function GetNumGuildMembers() return #_py_roster end
function GetGuildRosterInfo(i)
    local entry = _py_roster[i]
    if not entry then return nil end
    return entry[1], 'Member', 1, 60, 'Warrior', 'Stormwind', nil, nil, entry[2], nil, 'WARRIOR'
end
function UIDropDownMenu_SetText(f, t) if f then f.text = t end end
function UIDropDownMenu_SetWidth() end
function UIDropDownMenu_JustifyText() end
function UIDropDownMenu_Initialize(f, fn) if f then f.init = fn end end
function UIDropDownMenu_CreateInfo() return {} end
function UIDropDownMenu_AddButton() end

local methods = {enabled = true}
function methods:SetText(v) self.text = v or '' end
function methods:GetText() return rawget(self, 'text') or '' end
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
function methods:IsEnabled() return self.enabled ~= false end
function UIDropDownMenu_DisableDropDown(f) if f then f.isDisabled = 1 end end
function UIDropDownMenu_EnableDropDown(f) if f then f.isDisabled = nil end end
function UIDropDownMenu_IsEnabled(f) return not f.isDisabled end
function methods:GetFrameLevel() return 1 end
function methods:GetStringHeight() return 18 end
function methods:GetParent() return self.parent end
function methods:CreateFontString() return CreateFrame('FontString') end
function methods:CreateTexture() return CreateFrame('Texture') end
local meta = {__index = function(_, k)
    if k == 'tabBar' or k == 'TitleText' or k == 'CloseButton' then return nil end
    return methods[k] or function() end
end}
createdFrames = {}
function CreateFrame(kind, name, parent, template)
    local f = setmetatable({scripts={}, hooks={}, points={}, enabled=true, kind=kind, parent=parent, template=template}, meta)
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


def flush_from(sender_lua, sender_name, receivers):
    sender_lua.execute("""
        _t = _t + 30
        for _, fn in ipairs(C_Timer.tickers) do fn() end
    """)
    sent = sender_lua.eval("OldKraken.Communication.sent")
    for item in sent.values():
        kind, payload = item['kind'], item['payload']
        for recv in receivers:
            recv.globals()._tmp_sender = sender_name
            recv.globals()._tmp_kind = kind
            recv.globals()._tmp_payload = payload
            recv.execute("""
                local h = OldKraken.Communication.handlers[_tmp_kind]
                if h then h(_tmp_sender, nil, _tmp_payload) end
            """)
    sender_lua.execute("OldKraken.Communication.sent = {}")


def _to_py(v):
    if hasattr(v, 'items'):
        return {k: _to_py(val) for k, val in v.items()}
    return v


def _to_lua(lua, v):
    if isinstance(v, dict):
        return lua.table_from({k: _to_lua(lua, val) for k, val in v.items()})
    return v


def reload_client(old_lua, name, roster_state):
    saved_events = _to_py(old_lua.eval("OldKraken.DB.events"))
    return make_client(name, roster_state, initial_events=saved_events)


def test_cevast_protocol_and_reload():
    roster = [['Alice', True], ['Bob', True], ['Carol', True], ['Dave', False]]
    alice = make_client('Alice', roster)
    bob = make_client('Bob', roster)
    carol = make_client('Carol', roster)

    alice.execute("""
        local ev = OldKraken.GuildEvents
        assert(ev:Create('UBRS Raid', 'Initial', now + 7200, 'raid', 10, 'ubrs'))
        local stored = OldKraken.DB.events.guildCalendarV1['Test Realm\\001Guild\\001Alice']
        for k, v in pairs(stored.owned) do _key = k; _ev = v end
        assert(ev:AddAssistant(_key, 'Alice') == false, 'cannot add self')
        assert(ev:AddAssistant(_key, 'Outsider') == false, 'cannot add non-guild member')
        assert(ev:AddAssistant(_key, 'Bob') == true)
        -- Re-adding existing assistant succeeds without bumping assistantRev
        assert(ev:AddAssistant(_key, 'Bob') == true)
        assert(_ev.rev == 1, 'AddAssistant must not touch e.rev')
        assert(_ev.assistantRev == 1)
    """)
    flush_from(alice, 'Alice', [bob, carol])

    bob.execute("""
        local stored = OldKraken.DB.events.guildCalendarV1['Test Realm\\001Guild\\001Bob']
        local seen
        for k, v in pairs(stored.observed) do _key = k; seen = v end
        assert(seen ~= nil and seen.assistants.Bob == true and seen.assistantRev == 1)
        assert(seen.rev == 1)
        -- Spoofed CEVAST from Carol must be rejected
        OldKraken.Communication.handlers.CEVAST('Carol', nil, OldKraken.GroupFinder._pack({seen.id, 2, 1, 'Carol'}))
        assert(seen.assistants.Carol == nil and seen.assistantRev == 1)
        -- Stale / duplicate assistantRev must be rejected
        OldKraken.Communication.handlers.CEVAST('Alice', nil, OldKraken.GroupFinder._pack({seen.id, 1, 1, 'Carol'}))
        assert(seen.assistants.Carol == nil and seen.assistants.Bob == true)
        -- Owner in list / duplicates / invalid count must be rejected
        OldKraken.Communication.handlers.CEVAST('Alice', nil, OldKraken.GroupFinder._pack({seen.id, 2, 1, 'Alice'}))
        assert(seen.assistantRev == 1)
        OldKraken.Communication.handlers.CEVAST('Alice', nil, OldKraken.GroupFinder._pack({seen.id, 2, 2, 'Bob', 'Bob'}))
        assert(seen.assistantRev == 1)
        OldKraken.Communication.handlers.CEVAST('Alice', nil, OldKraken.GroupFinder._pack({seen.id, 2, 11, 'A','B','C','D','E','F','G','H','I','J','K'}))
        assert(seen.assistantRev == 1)
        -- Control chars in assistant name or missing direct event must be rejected
        OldKraken.Communication.handlers.CEVAST('Alice', nil, OldKraken.GroupFinder._pack({seen.id, 2, 1, 'Bad\\nName'}))
        assert(seen.assistantRev == 1)
        OldKraken.Communication.handlers.CEVAST('Alice', nil, OldKraken.GroupFinder._pack({'missing-event-id', 2, 1, 'Bob'}))
        assert(seen.assistantRev == 1)
        -- Valid empty snapshot clears assistants
        OldKraken.Communication.handlers.CEVAST('Alice', nil, OldKraken.GroupFinder._pack({seen.id, 2, 0}))
        assert(seen.assistants.Bob == nil and seen.assistantRev == 2)
        -- Restore Bob via rev 3 for reload check
        OldKraken.Communication.handlers.CEVAST('Alice', nil, OldKraken.GroupFinder._pack({seen.id, 3, 1, 'Bob'}))
        assert(seen.assistants.Bob == true and seen.assistantRev == 3)
    """)

    bob2 = reload_client(bob, 'Bob', roster)
    bob2.execute("""
        local stored = OldKraken.DB.events.guildCalendarV1['Test Realm\\001Guild\\001Bob']
        local seen
        for _, v in pairs(stored.observed) do seen = v end
        assert(seen and seen.assistants.Bob == true and seen.assistantRev == 3, 'assistants and assistantRev must survive /reload')
    """)


def test_cevact_flow_dedup_ratelimit_and_revocation():
    roster = [['Alice', True], ['Bob', True], ['Carol', True]]
    alice = make_client('Alice', roster)
    bob = make_client('Bob', roster)
    carol = make_client('Carol', roster)

    alice.execute("""
        local ev = OldKraken.GuildEvents
        assert(ev:Create('Raid', 'Desc 0', now + 7200, 'raid', 2, 'ubrs'))
        local stored = OldKraken.DB.events.guildCalendarV1['Test Realm\\001Guild\\001Alice']
        for k, v in pairs(stored.owned) do _key = k; _ev = v end
        assert(ev:AddAssistant(_key, 'Bob'))
        OldKraken.Communication.handlers.CEVRSVP('Carol', nil, OldKraken.GroupFinder._pack({'Alice', _ev.id, 'dps', 10}))
    """)
    flush_from(alice, 'Alice', [bob, carol])

    # Bob requests description edit + decide accepted
    bob.execute("""
        local ev = OldKraken.GuildEvents
        local stored = OldKraken.DB.events.guildCalendarV1['Test Realm\\001Guild\\001Bob']
        for k, v in pairs(stored.observed) do _key = k; _ev = v end
        assert(ev:IsOwnerOnline(_key) == true)
        assert(ev:CanEditDescription(_key) == true)
        assert(ev:CanManageSignups(_key) == true)
        assert(ev:CanEditEvent(_key) == false)
        -- Assistant cannot mutate locally
        assert(ev:Edit(_key, 'Hack', 'Hack', now + 7200, 'raid', 2, 'ubrs') == false)
        assert(ev:Decide(_key, 'Carol', 'accepted') == false)
        assert(ev:Cancel(_key) == false)
        assert(ev:AddAssistant(_key, 'Carol') == false)

        assert(ev:RequestAssistantDescription(_key, 'Desc by Bob') == true)
        assert(_ev.description == 'Desc 0', 'assistant must not mutate description locally before CEVENT')
        _real_desc_payload = OldKraken.Communication.sent[1].payload
        assert(ev:RequestAssistantDecision(_key, 'Carol', 'accepted') == true)
        assert(_ev.statuses.Carol == 'pending', 'assistant must not mutate status locally before CEVENT')
    """)
    real_desc_payload = bob.eval("_real_desc_payload")
    flush_from(bob, 'Bob', [alice, carol])
    # Owner processed CEVACT and queued CEVENT -> flush to Bob & Carol
    flush_from(alice, 'Alice', [bob, carol])

    bob.execute("""
        local stored = OldKraken.DB.events.guildCalendarV1['Test Realm\\001Guild\\001Bob']
        local seen = stored.observed[_key]
        assert(seen.description == 'Desc by Bob', 'expected authoritative description after CEVENT')
        assert(seen.statuses.Carol == 'accepted', 'expected authoritative status after CEVENT')
    """)

    # Dedup across owner /reload: replay exact payload generated by RequestAssistantDescription()
    alice2 = reload_client(alice, 'Alice', roster)
    alice2.globals()._replay_payload = real_desc_payload
    alice2.execute("""
        local stored = OldKraken.DB.events.guildCalendarV1['Test Realm\\001Guild\\001Alice']
        for k, v in pairs(stored.owned) do _key = k; _ev = v end
        local revBeforeReplay = _ev.rev
        OldKraken.Communication.handlers.CEVACT('Bob', nil, _replay_payload)
        _ev = OldKraken.DB.events.guildCalendarV1['Test Realm\\001Guild\\001Alice'].owned[_key]
        assert(_ev.description == 'Desc by Bob' and _ev.rev == revBeforeReplay, 'replayed real CEVACT payload after owner /reload must be ignored')
    """)
    # Send a new RequestAssistantDescription('First') from Bob, deliver to Alice, reload Alice, and replay exact payload again
    bob.execute("""
        assert(OldKraken.GuildEvents:RequestAssistantDescription(_key, 'First') == true)
        _real_first_payload = OldKraken.Communication.sent[1].payload
    """)
    real_first_payload = bob.eval("_real_first_payload")
    flush_from(bob, 'Bob', [alice2, carol])
    alice3 = reload_client(alice2, 'Alice', roster)
    alice3.globals()._replay_first = real_first_payload
    alice3.execute("""
        local stored = OldKraken.DB.events.guildCalendarV1['Test Realm\\001Guild\\001Alice']
        for k, v in pairs(stored.owned) do _key = k; _ev = v end
        local r = _ev.rev
        assert(_ev.description == 'First')
        OldKraken.Communication.handlers.CEVACT('Bob', nil, _replay_first)
        _ev = OldKraken.DB.events.guildCalendarV1['Test Realm\\001Guild\\001Alice'].owned[_key]
        assert(_ev.description == 'First' and _ev.rev == r, 'duplicate real RequestAssistantDescription payload after owner /reload must be ignored')
        -- Non-assistant Carol rejected
        OldKraken.Communication.handlers.CEVACT('Carol', nil, OldKraken.GroupFinder._pack({'Alice', _ev.id, 'r-c1', 'desc', 'By Carol'}))
        _ev = OldKraken.DB.events.guildCalendarV1['Test Realm\\001Guild\\001Alice'].owned[_key]
        assert(_ev.description == 'First' and _ev.rev == r)
        -- Spoofed owner rejected
        OldKraken.Communication.handlers.CEVACT('Bob', nil, OldKraken.GroupFinder._pack({'Bob', _ev.id, 'r-b2', 'desc', 'Spoof'}))
        _ev = OldKraken.DB.events.guildCalendarV1['Test Realm\\001Guild\\001Alice'].owned[_key]
        assert(_ev.description == 'First' and _ev.rev == r)
        -- Invalid action rejected
        OldKraken.Communication.handlers.CEVACT('Bob', nil, OldKraken.GroupFinder._pack({'Alice', _ev.id, 'r-b3', 'cancel', 'x'}))
        _ev = OldKraken.DB.events.guildCalendarV1['Test Realm\\001Guild\\001Alice'].owned[_key]
        assert(_ev.cancelled == false and _ev.rev == r)
        -- Rate limit (10 per 10s)
        _t = _t + 20
        for i = 1, 12 do
            OldKraken.Communication.handlers.CEVACT('Bob', nil, OldKraken.GroupFinder._pack({'Alice', _ev.id, 'rl-' .. i, 'desc', 'D' .. i}))
        end
        _ev = OldKraken.DB.events.guildCalendarV1['Test Realm\\001Guild\\001Alice'].owned[_key]
        assert(_ev.description == 'D10' and _ev.rev == r + 10, 'rate limit must block > 10 requests in 10s window')
        -- Offline assistant CEVACT must be rejected on owner side
        _t = _t + 20
    """)
    roster[1][1] = False
    alice3.globals()._py_roster = alice3.table_from([alice3.table_from([n, o]) for n, o in roster])
    alice3.execute("""
        for _, f in ipairs(createdFrames) do
            if f.scripts and f.scripts.OnEvent then f.scripts.OnEvent(f, 'GUILD_ROSTER_UPDATE') end
        end
        local _ev = OldKraken.DB.events.guildCalendarV1['Test Realm\\001Guild\\001Alice'].owned[_key]
        local revBeforeOffline = _ev.rev
        OldKraken.Communication.handlers.CEVACT('Bob', nil, OldKraken.GroupFinder._pack({'Alice', _ev.id, 'r-offline-bob', 'desc', 'Offline Bob'}))
        _ev = OldKraken.DB.events.guildCalendarV1['Test Realm\\001Guild\\001Alice'].owned[_key]
        assert(_ev.description == 'D10' and _ev.rev == revBeforeOffline, 'CEVACT from offline assistant must be rejected on owner side')
    """)
    roster[1][1] = True
    alice3.globals()._py_roster = alice3.table_from([alice3.table_from([n, o]) for n, o in roster])
    alice3.execute("""
        for _, f in ipairs(createdFrames) do
            if f.scripts and f.scripts.OnEvent then f.scripts.OnEvent(f, 'GUILD_ROSTER_UPDATE') end
        end
        local _ev = OldKraken.DB.events.guildCalendarV1['Test Realm\\001Guild\\001Alice'].owned[_key]
        local revBeforeRevoke = _ev.rev
        -- Revocation immediately blocks further CEVACT
        assert(OldKraken.GuildEvents:RemoveAssistant(_key, 'Bob'))
        OldKraken.Communication.handlers.CEVACT('Bob', nil, OldKraken.GroupFinder._pack({'Alice', _ev.id, 'r-after-revoke', 'desc', 'After revoke'}))
        _ev = OldKraken.DB.events.guildCalendarV1['Test Realm\\001Guild\\001Alice'].owned[_key]
        assert(_ev.description == 'D10' and _ev.rev == revBeforeRevoke)
    """)


def test_owner_online_offline_and_ui_restrictions():
    roster = [['Alice', True], ['Bob', True]]
    alice = make_client('Alice', roster)
    bob = make_client('Bob', roster)

    alice.execute("""
        local ev = OldKraken.GuildEvents
        assert(ev:Create('Raid', 'Desc', now + 7200, 'raid', 10, 'ubrs'))
        local stored = OldKraken.DB.events.guildCalendarV1['Test Realm\\001Guild\\001Alice']
        for k, v in pairs(stored.owned) do _key = k; _ev = v end
        assert(ev:AddAssistant(_key, 'Bob'))
    """)
    flush_from(alice, 'Alice', [bob])

    bob.execute("""
        local ev = OldKraken.GuildEvents
        local stored = OldKraken.DB.events.guildCalendarV1['Test Realm\\001Guild\\001Bob']
        for k, v in pairs(stored.observed) do _key = k; _ev = v end
        ev:Show()
        ev:ShowEvent(_key)
        local w = OldKrakenEventsFrame
        assert(w.editDesc and w.editDesc:IsShown() and w.editDesc:IsEnabled(), 'assistant must see enabled editDesc when owner online')
        assert(not w.edit:IsShown() and not w.assistantsBtn:IsShown() and not w.cancel:IsShown(), 'assistant must not see owner-only controls')

        -- Open description-only editor while owner online
        assert(w:OpenEditDescription(_key) == true)
        assert(w.creationMode == true and w.submit:GetText() == 'Зберегти опис')
        assert(not w.title:IsEnabled() and not w.size:IsEnabled() and not w.dateButton:IsEnabled())
        assert(not UIDropDownMenu_IsEnabled(w.hourMenu) and not UIDropDownMenu_IsEnabled(w.minuteMenu))
    """)

    # Owner goes offline -> GUILD_ROSTER_UPDATE
    roster[0][1] = False
    bob.globals()._py_roster = bob.table_from([bob.table_from([n, o]) for n, o in roster])
    bob.execute("""
        for _, f in ipairs(createdFrames) do
            if f.scripts and f.scripts.OnEvent then f.scripts.OnEvent(f, 'GUILD_ROSTER_UPDATE') end
        end
        local w = OldKrakenEventsFrame
        assert(OldKraken.GuildEvents:IsOwnerOnline(_key) == false)
        assert(OldKraken.GuildEvents:CanEditDescription(_key) == false)
        -- Submit while owner offline must fail without sending CEVACT
        OldKraken.Communication.sent = {}
        w.description:SetText('Offline attempt')
        w.submit.scripts.OnClick(w.submit)
        assert(#OldKraken.Communication.sent == 0, 'CEVACT must not be sent when owner went offline')
        -- Switch back to view -> editDesc disabled
        w.eventsTab.scripts.OnClick(w.eventsTab)
        assert(w.editDesc:IsShown() and not w.editDesc:IsEnabled(), 'editDesc must disable when owner offline')
    """)

    # Owner brings Alice back online, Bob opens OpenEditDescription, then Alice revokes Bob via UI
    roster[0][1] = True
    bob.globals()._py_roster = bob.table_from([bob.table_from([n, o]) for n, o in roster])
    bob.execute("""
        for _, f in ipairs(createdFrames) do
            if f.scripts and f.scripts.OnEvent then f.scripts.OnEvent(f, 'GUILD_ROSTER_UPDATE') end
        end
        local w = OldKrakenEventsFrame
        assert(w:OpenEditDescription(_key) == true)
    """)

    alice.execute("""
        local ev = OldKraken.GuildEvents
        ev:Show()
        ev:ShowEvent(_key)
        local w = OldKrakenEventsFrame
        assert(w.assistantsBtn:IsShown() and w.assistantsBtn:IsEnabled())
        w.assistantsBtn.scripts.OnClick(w.assistantsBtn)
        assert(w.assistantsPanel:IsShown())
        assert(#w.assistantsPanel.candidateRows == 5, 'candidate list must be bounded to 5 visible rows')
        assert(w.assistantsPanel.searchInput ~= nil and w.assistantsPanel.addButton ~= nil)
        -- Remove Bob via UI panel row button
        local row = w.assistantsPanel.rows[1]
        assert(row and row:IsShown() and row.remove)
        row.remove.scripts.OnClick(row.remove)
        assert(not (_ev.assistants and _ev.assistants['Bob']))
        -- Search 'Bo' -> select Bob -> click Add -> Bob is added back
        w.assistantsPanel.searchInput:SetText('Bo')
        w.assistantsPanel.searchInput.scripts.OnTextChanged(w.assistantsPanel.searchInput)
        local c1 = w.assistantsPanel.candidateRows[1]
        local c2 = w.assistantsPanel.candidateRows[2]
        assert(c1:IsShown() and c1.memberName == 'Bob' and not c2:IsShown(), 'search for Bo must filter to only Bob')
        c1.scripts.OnClick(c1)
        w.assistantsPanel.addButton.scripts.OnClick(w.assistantsPanel.addButton)
        assert(_ev.assistants and _ev.assistants['Bob'] == true and w.assistantsPanel.rows[1]:IsShown(), 'Add button must add selected candidate')
        -- Remove Bob again for the remaining revocation check
        w.assistantsPanel.rows[1].remove.scripts.OnClick(w.assistantsPanel.rows[1].remove)
        assert(not (_ev.assistants and _ev.assistants['Bob']))
        -- Oversized CEVACT (> 600B) is rejected
        local beforeRev = _ev.rev
        local huge = string.rep('x', 610)
        OldKraken.Communication.handlers.CEVACT('Bob', nil, huge)
        assert(_ev.rev == beforeRev, 'oversized CEVACT must be rejected')
    """)
    flush_from(alice, 'Alice', [bob])

    bob.execute("""
        local w = OldKrakenEventsFrame
        OldKraken.Communication.sent = {}
        w.description:SetText('After UI revoke')
        w.submit.scripts.OnClick(w.submit)
        assert(#OldKraken.Communication.sent == 0, 'revoked assistant must not send CEVACT from open form')
    """)


def test_incomplete_guild_roster_and_limit():
    roster = [['Alice', True]] + [[f'M{i}', True] for i in range(1, 12)]
    alice = make_client('Alice', roster)
    alice.execute("""
        local ev = OldKraken.GuildEvents
        assert(ev:Create('Cap Raid', 'Desc', now + 7200, 'raid', 10, 'ubrs'))
        local stored = OldKraken.DB.events.guildCalendarV1['Test Realm\\001Guild\\001Alice']
        for k, v in pairs(stored.owned) do _key = k; _ev = v end
        for i = 1, 10 do
            assert(ev:AddAssistant(_key, 'M' .. i) == true)
        end
        assert(ev:AddAssistant(_key, 'M11') == false, 'must enforce MAX_ASSISTANTS = 10')
    """)

    # Incomplete roster scan: GetNumGuildMembers=2, index 2 returns nil -> must not mark rosterLoaded=true
    bob = make_client('Bob', [['Alice', True], ['Bob', True]])
    bob.execute("""
        OldKraken.Communication.handlers.CVNEW('Alice', nil, OldKraken.GroupFinder._pack({
            'ev-partial', 'Alice', 1, now + 7200, 'raid', 10, 0, 'Raid', 'Desc', 0, 'ubrs', ''
        }))
        local stored = OldKraken.DB.events.guildCalendarV1['Test Realm\\001Guild\\001Bob']
        for k, _ in pairs(stored.observed) do _key = k end
        assert(OldKraken.GuildEvents:IsOwnerOnline(_key) == true)
        -- Simulate incomplete roster after GUILD_ROSTER_UPDATE
        local origRoster = GetGuildRosterInfo
        function GetNumGuildMembers() return 2 end
        function GetGuildRosterInfo(i)
            if i == 1 then return 'Bob', 'Member', 1, 60, 'Warrior', 'Stormwind', nil, nil, true, nil, 'WARRIOR' end
            return nil
        end
        for _, f in ipairs(createdFrames) do
            if f.scripts and f.scripts.OnEvent then f.scripts.OnEvent(f, 'GUILD_ROSTER_UPDATE') end
        end
        assert(OldKraken.GuildEvents:IsOwnerOnline(_key) == false, 'incomplete roster must fail closed and not mark partial cache as loaded')
        -- Once full roster is available again, next GUILD_ROSTER_UPDATE restores online state
        GetGuildRosterInfo = origRoster
        for _, f in ipairs(createdFrames) do
            if f.scripts and f.scripts.OnEvent then f.scripts.OnEvent(f, 'GUILD_ROSTER_UPDATE') end
        end
        assert(OldKraken.GuildEvents:IsOwnerOnline(_key) == true)
    """)


def test_real_communication_cevact_cevast_integration():
    def build_real_client(name, roster_state):
        lua = LuaRuntime(unpack_returned_tuples=True)
        lua.globals()._char_name = name
        lua.globals()._py_roster = lua.table_from([lua.table_from([n, o]) for n, o in roster_state])
        lua.execute(r"""
OldKraken = {
    name = 'OldKraken',
    DB = {events = {}, settings = {language = 'ukUA'}},
    _listeners = {},
    GroupFinder = {},
    UIStyle = {Colors = {brandGold={0.88,0.69,0.32,1}, mutedText={0.63,0.67,0.73}, text={0.93,0.94,0.96}, danger={1,0.48,0.43,1}, success={0.41,0.86,0.55,1}, neutral={0.63,0.67,0.73,1}, divider={0.20,0.23,0.29,0.85}, button={0.1,0.1,0.1,1}, buttonEdge={0.2,0.2,0.2,1}, primaryButton={0.2,0.3,0.5,1}, primaryButtonEdge={0.4,0.5,0.8,1}}},
}
StaticPopupDialogs = {}
function OldKraken:On(n, cb) self._listeners[n]=self._listeners[n] or {}; table.insert(self._listeners[n], cb) end
function OldKraken:Fire(n, ...) for _, cb in ipairs(self._listeners[n] or {}) do cb(...) end end
function OldKraken:Print() end
function OldKraken:PrintError() end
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
function GetGuildInfo() return 'Guild' end
function GetRealmName() return 'Test Realm' end
function IsInGuild() return true end
function GetNumGuildMembers() return #_py_roster end
function GetGuildRosterInfo(i)
    local entry = _py_roster[i]
    if not entry then return nil end
    return entry[1], 'Member', 1, 60, 'Warrior', 'Stormwind', nil, nil, entry[2], nil, 'WARRIOR'
end
now = 1700000000
_t = 100
date = os.date
time = os.time
function GetServerTime() return now end
function GetTime() return _t end
function strsplit(delimiter, s)
    return s:match('^([^%^]*)%^([^%^]*)%^([^%^]*)%^([^%^]*)$')
end
Enum = {SendAddonMessageResult = { Success=0 }}
wireOut = {}
C_ChatInfo = {
    RegisterAddonMessagePrefix = function() return true end,
    SendAddonMessage = function(prefix, message, channel)
        table.insert(wireOut, message)
        return 0
    end
}
C_Timer = {After=function(_, fn) fn() end, tickers={}, NewTicker=function(_, fn) table.insert(C_Timer.tickers, fn) end}
createdFrames = {}
function CreateFrame()
    local f = {scripts={}, RegisterEvent=function() end, SetScript=function(self, ev, fn) self.scripts[ev]=fn end}
    createdFrames[#createdFrames+1] = f
    return f
end
""")
        lua.execute((ROOT / 'Locale.lua').read_text(encoding='utf-8'))
        lua.execute((ROOT / 'Communication.lua').read_text(encoding='utf-8'))
        lua.execute((ROOT / 'ActivityCatalog.lua').read_text(encoding='utf-8'))
        lua.execute((ROOT / 'GuildEvents.lua').read_text(encoding='utf-8'))
        lua.execute("""
            for _, f in ipairs(createdFrames) do
                if f.scripts and f.scripts.OnEvent then
                    f.scripts.OnEvent(f, 'PLAYER_LOGIN')
                    f.scripts.OnEvent(f, 'GUILD_ROSTER_UPDATE')
                end
            end
            OldKraken.Communication.ready = true
        """)
        return lua

    roster = [['Alice', True], ['Bob', True], ['Carol', True]]
    alice = build_real_client('Alice', roster)
    bob = build_real_client('Bob', roster)
    carol = build_real_client('Carol', roster)

    # Verify CEVAST/CEVACT registered in real Communication (duplicate RegisterHandler must fail)
    alice.execute("""
        local c = OldKraken.Communication
        assert(not c:RegisterHandler('CEVAST', function() end), 'CEVAST must already be registered')
        assert(not c:RegisterHandler('CEVACT', function() end), 'CEVACT must already be registered')
        local ev = OldKraken.GuildEvents
        assert(ev:Create('Real Comm Raid', 'Init', now + 7200, 'raid', 10, 'ubrs'))
        local stored = OldKraken.DB.events.guildCalendarV1['Test Realm\\001Guild\\001Alice']
        for k, _ in pairs(stored.owned) do _key = k end
        assert(ev:AddAssistant(_key, 'Bob'))
        _t = _t + 30
        for _, fn in ipairs(C_Timer.tickers) do fn() end
        -- Pump queued Communication frames (CVNEW + CEVAST)
        for _ = 1, 10 do
            _t = _t + 1
            for _, fn in ipairs(C_Timer.tickers) do fn() end
        end
        assert(#wireOut >= 2, 'real Communication must emit wire frames for CVNEW and CEVAST')
        local firstEvIdx, firstAstIdx
        for i, frame in ipairs(wireOut) do
            if not firstEvIdx and frame:match('^GF2%^CVNEW%^') then firstEvIdx = i end
            if not firstAstIdx and frame:match('^GF2%^CEVAST%^') then firstAstIdx = i end
        end
        assert(firstEvIdx and firstAstIdx and firstEvIdx < firstAstIdx, 'CVNEW must be emitted before CEVAST')
    """)

    for msg in alice.eval("wireOut").values():
        bob.globals()._msg = msg
        bob.execute("OldKraken.Communication:OnAddonMessage(OldKraken.Communication.PREFIX, _msg, 'GUILD', 'Alice')")
        # Carol receives CVNEW, but drops CEVAST to simulate missed/rejected CEVAST
        if not str(msg).startswith('GF2^CEVAST^'):
            carol.globals()._msg = msg
            carol.execute("OldKraken.Communication:OnAddonMessage(OldKraken.Communication.PREFIX, _msg, 'GUILD', 'Alice')")
    alice.execute("wireOut = {}")
    carol.execute("wireOut = {}")

    carol.execute("""
        local stored = OldKraken.DB.events.guildCalendarV1['Test Realm\\001Guild\\001Carol']
        local key
        for k, _ in pairs(stored.observed) do key = k end
        assert(key ~= nil and stored.observed[key].assistants.Bob == nil, 'Carol dropped CEVAST so assistants must be empty initially')
        -- Carol sends CEVQUERY through real Communication
        assert(OldKraken.Communication:SendProtocol('CEVQUERY', '') == true)
        for _ = 1, 5 do
            _t = _t + 1
            for _, fn in ipairs(C_Timer.tickers) do fn() end
        end
        assert(#wireOut >= 1)
    """)

    for msg in carol.eval("wireOut").values():
        alice.globals()._msg = msg
        alice.execute("_t = _t + 30; OldKraken.Communication:OnAddonMessage(OldKraken.Communication.PREFIX, _msg, 'GUILD', 'Carol')")
    carol.execute("wireOut = {}")

    # Alice processes queued dirty CEVENT + CEVAST and emits them over real Communication
    alice.execute("""
        _t = _t + 30
        for _, fn in ipairs(C_Timer.tickers) do fn() end
        for _ = 1, 10 do
            _t = _t + 1
            for _, fn in ipairs(C_Timer.tickers) do fn() end
        end
        local sawEvent, sawAst = false, false
        for _, frame in ipairs(wireOut) do
            if frame:match('^GF2%^CEVENT%^') then sawEvent = true end
            if frame:match('^GF2%^CEVAST%^') then sawAst = true end
        end
        assert(sawEvent and sawAst, 'CEVQUERY response must emit both CEVENT and CEVAST')
    """)
    for msg in alice.eval("wireOut").values():
        carol.globals()._msg = msg
        carol.execute("OldKraken.Communication:OnAddonMessage(OldKraken.Communication.PREFIX, _msg, 'GUILD', 'Alice')")
    alice.execute("wireOut = {}")

    carol.execute("""
        local stored = OldKraken.DB.events.guildCalendarV1['Test Realm\\001Guild\\001Carol']
        local key
        for k, _ in pairs(stored.observed) do key = k end
        assert(stored.observed[key].assistants.Bob == true, 'CEVQUERY recovery must restore assistants snapshot via CEVAST')
    """)

    # Bob sends CEVACT through real Communication -> check priority 0 vs priority 1 and delivery to Alice
    bob.execute("""
        local stored = OldKraken.DB.events.guildCalendarV1['Test Realm\\001Guild\\001Bob']
        local key
        for k, v in pairs(stored.observed) do key = k end
        assert(stored.observed[key].assistants.Bob == true, 'CEVAST over real Communication must populate assistants')
        assert(OldKraken.GuildEvents:RequestAssistantDescription(key, 'Via Real Comm') == true)
        local c = OldKraken.Communication
        local sawAct = false
        for _, q in ipairs(c.queue) do if q.job and q.job.kind == 'CEVACT' and q.priority == 0 then sawAct = true end end
        assert(sawAct, 'CEVACT must enter real Communication queue with priority 0')
        -- Also verify CEVAST has priority 1 when queued directly
        assert(c:SendProtocol('CEVAST', '1:x1:01:0') == true)
        local sawAst = false
        for _, q in ipairs(c.queue) do if q.job and q.job.kind == 'CEVAST' and q.priority == 1 then sawAst = true end end
        assert(sawAst, 'CEVAST must have priority 1')
        -- Pump real Communication queue (CEVACT priority 0 pumps first)
        for _ = 1, 10 do
            _t = _t + 1
            for _, fn in ipairs(C_Timer.tickers) do fn() end
        end
        assert(#wireOut >= 1)
    """)

    for msg in bob.eval("wireOut").values():
        alice.globals()._msg = msg
        alice.execute("OldKraken.Communication:OnAddonMessage(OldKraken.Communication.PREFIX, _msg, 'GUILD', 'Bob')")

    alice.execute("""
        local ev = OldKraken.DB.events.guildCalendarV1['Test Realm\\001Guild\\001Alice'].owned[_key]
        assert(ev.description == 'Via Real Comm', 'CEVACT over real Communication must update owner event')
    """)


def test_create_immediate_cvnew_dirty_fallback_and_sync_on_open():
    roster = [['Alice', True], ['Bob', True]]
    alice = make_client('Alice', roster)
    alice.execute("""
        local ev = OldKraken.GuildEvents
        local c = OldKraken.Communication
        c.sent = {}

        -- 1) Successful immediate CVNEW on Create() clears dirty/newDirty -> next ticker emits nothing
        assert(ev:Create('Immediate Raid', 'Desc', now + 7200, 'raid', 10, 'ubrs'))
        assert(#c.sent == 1 and c.sent[1].kind == 'CVNEW', 'Create must immediately queue CVNEW')
        c.sent = {}
        _t = _t + 5
        for _, fn in ipairs(C_Timer.tickers) do fn() end
        for _, m in ipairs(c.sent) do
            assert(m.kind ~= 'CEVENT' and m.kind ~= 'CVNEW', 'successful immediate CVNEW must not duplicate CEVENT on next ticker')
        end

        -- 2) Failed SendProtocol on Create() preserves dirty/newDirty -> next ticker retries CVNEW
        c.sent = {}
        local origSend = c.SendProtocol
        function c:SendProtocol() return false end
        assert(ev:Create('Deferred Raid', 'Desc', now + 7200, 'raid', 10, 'ubrs'))
        assert(#c.sent == 0)
        c.SendProtocol = origSend
        _t = _t + 5
        for _, fn in ipairs(C_Timer.tickers) do fn() end
        assert(#c.sent == 1 and c.sent[1].kind == 'CVNEW', 'dirty/newDirty must retry CVNEW on next ticker when SendProtocol failed')

        -- 3) requestSyncOnOpen via Show(): connect() already set lastUiQuery on login, so immediate Show() <20s is throttled
        c.sent = {}
        ev:Show()
        assert(#c.sent == 0, 'Show() within 20s of connect() CEVQUERY must not send duplicate CEVQUERY')
        _t = _t + 30
        ev:Show()
        assert(#c.sent == 1 and c.sent[1].kind == 'CEVQUERY', 'open after 20s must send CEVQUERY')
        c.sent = {}
        _t = _t + 10
        ev:Show()
        assert(#c.sent == 0, 're-open within 20s must be throttled')

        -- Queue > 8 skips CEVQUERY
        _t = _t + 25
        for i = 1, 9 do c.queue[i] = {id = i} end
        ev:Show()
        assert(#c.sent == 0, 'CEVQUERY must be skipped when queue > 8')
        c.queue = {}

        -- Failed SendProtocol does not update lastUiQuery -> immediate retry succeeds once transport recovers
        function c:SendProtocol() return false end
        ev:Show()
        assert(#c.sent == 0)
        c.SendProtocol = origSend
        ev:Show()
        assert(#c.sent == 1 and c.sent[1].kind == 'CEVQUERY', 'failed SendProtocol must not block subsequent CEVQUERY retry')
    """)


if __name__ == '__main__':
    test_cevast_protocol_and_reload()
    test_cevact_flow_dedup_ratelimit_and_revocation()
    test_owner_online_offline_and_ui_restrictions()
    test_incomplete_guild_roster_and_limit()
    test_real_communication_cevact_cevast_integration()
    test_create_immediate_cvnew_dirty_fallback_and_sync_on_open()
    print('GuildEvents assistants checks passed')
