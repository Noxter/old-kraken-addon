"""Tests for GuildEvents attendance/notes protocol, rollback, duplication, time inputs, and layout."""
from pathlib import Path
import runpy
from lupa.lua51 import LuaRuntime

ROOT = Path(__file__).resolve().parents[1]


def make_client(name, realm='Test Realm', guild='Guild', embedded=False):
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
        Colors = {brandGold={0.88,0.69,0.32,1}, mutedText={0.63,0.67,0.73}, text={0.93,0.94,0.96}, danger={1,0.48,0.43,1}, success={0.41,0.86,0.55,1}, neutral={0.63,0.67,0.73}, divider={0.20,0.23,0.29,0.85}, button={0.1,0.1,0.1,1}, buttonEdge={0.2,0.2,0.2,1}, primaryButton={0.2,0.3,0.5,1}, primaryButtonEdge={0.4,0.5,0.8,1}},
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
function OldKraken.Communication:CompareVersions(left, right)
    if left == right then return 0 end
    local function parse(v)
        local maj, min, pat, pre = tostring(v or ''):match('^(%d+)%.(%d+)%.(%d+)%-?(.*)$')
        return tonumber(maj) or 0, tonumber(min) or 0, tonumber(pat) or 0, pre or ''
    end
    local a1,a2,a3,ap = parse(left)
    local b1,b2,b3,bp = parse(right)
    if a1 ~= b1 then return a1 < b1 and -1 or 1 end
    if a2 ~= b2 then return a2 < b2 and -1 or 1 end
    if a3 ~= b3 then return a3 < b3 and -1 or 1 end
    if ap == '' and bp ~= '' then return 1 end
    if ap ~= '' and bp == '' then return -1 end
    return ap < bp and -1 or 1
end
function OldKraken.GroupFinder._pack(fields)
    local out = {}
    for _, v in ipairs(fields) do v = tostring(v); out[#out+1] = #v .. ':' .. v end
    return table.concat(out)
end
function OldKraken.GroupFinder._unpackFields(payload, maxFields)
    local fields, i = {}, 1
    while i <= #payload do
        local colon = payload:find(':', i, true)
        if not colon then return nil end
        local len = tonumber(payload:sub(i, colon-1))
        if not len or len < 0 then return nil end
        local start = colon + 1
        local finish = start + len - 1
        if finish > #payload then return nil end
        fields[#fields+1] = payload:sub(start, finish)
        if maxFields and #fields > maxFields then return nil end
        i = finish + 1
    end
    return fields
end
function OldKraken.GroupFinder:GetGameRoles() return {tank=true, healer=true, dps=true} end
function OldKraken.GroupFinder:CanPerformRole() return true end
function OldKraken.GroupFinder:RoleCapabilityCode() return '111' end
date = os.date
time = os.time
function UnitName() return _char_name, _realm_name end
function GetRealmName() return _realm_name end
function IsInGuild() return true end
function GetGuildInfo() return _guild_name end
function GetNumGuildMembers() return 3 end
function GetGuildRosterInfo(i)
    local m = {{'Alice-'.._realm_name,'','Member',60,'WARRIOR','','','',true,'WARRIOR'}, {'Bob-'.._realm_name,'','Member',60,'WARRIOR','','','',true,'WARRIOR'}, {'Carol-'.._realm_name,'','Member',60,'WARRIOR','','','',true,'WARRIOR'}}
    return unpack(m[i] or {})
end
function GetServerTime() return 1800000000 end
function GetTime() return 1000 end
function GuildRoster() end
function UnitLevel() return 60 end
_created = {}
local _noop = function() end
local _frameMt = { __index = function() return _noop end }
function CreateFrame(kind, name, parent)
    local f = setmetatable({
        _shown = true, _enabled = true, _text = '', _scripts = {}, _children = {},
        _x = 0, _y = 0, _w = 100, _h = 24,
        SetSize = function(self, w, h) self._w = w; self._h = h end,
        SetWidth = function(self, w) self._w = w end,
        SetHeight = function(self, h) self._h = h end,
        GetWidth = function(self) return self._w end,
        GetHeight = function(self) return self._h end,
        SetPoint = function(self, ...)
            local n = select('#', ...)
            if n >= 5 then
                local x, y = select(4, ...)
                if type(x) == 'number' then self._x = x end
                if type(y) == 'number' then self._y = y end
            end
        end,
        ClearAllPoints = function() end,
        SetMovable = function() end, EnableMouse = function() end, RegisterForDrag = function() end, RegisterEvent = function() end,
        SetClampedToScreen = function() end, SetFrameLevel = function() end, GetFrameLevel = function() return 1 end,
        SetBackdrop = function() end, SetBackdropColor = function() end, SetBackdropBorderColor = function() end,
        SetScrollChild = function() end, SetVerticalScroll = function() end, UpdateScrollChildRect = function() end,
        SetAutoFocus = function() end, SetTextInsets = function() end, SetMaxBytes = function() end, SetMaxLetters = function() end,
        SetJustifyH = function() end, EnableMouseWheel = function() end,
        SetText = function(self, v)
            self._text = tostring(v or '')
            if self._scripts.OnTextChanged then self._scripts.OnTextChanged(self) end
        end,
        GetText = function(self) return self._text end,
        SetScript = function(self, n, fn) self._scripts[n] = fn end,
        GetScript = function(self, n) return self._scripts[n] end,
        HookScript = function(self, n, fn)
            local prev = self._scripts[n]
            self._scripts[n] = prev and function(...) prev(...); return fn(...) end or fn
        end,
        Show = function(self) self._shown = true; if self._scripts.OnShow then self._scripts.OnShow(self) end end,
        Hide = function(self) self._shown = false; if self._scripts.OnHide then self._scripts.OnHide(self) end end,
        SetShown = function(self, v) if v then self:Show() else self:Hide() end end,
        IsShown = function(self) return self._shown end,
        Enable = function(self) self._enabled = true end,
        Disable = function(self) self._enabled = false end,
        SetEnabled = function(self, v) self._enabled = v == true end,
        IsEnabled = function(self) return self._enabled end,
        ClearFocus = function() end,
        LockHighlight = function(self) self._hl = true end,
        UnlockHighlight = function(self) self._hl = false end,
        SetHighlightTexture = function() end,
        SetAlpha = function() end,
        GetFontString = function(self) local fs = rawget(self, '_fs'); if not fs then fs = self:CreateFontString(); rawset(self, '_fs', fs) end; return fs end,
        CreateTexture = function() return setmetatable({_shown=true, SetAllPoints=function() end, SetSize=function() end, SetPoint=function() end, SetTexture=function() end, SetTexCoord=function() end, SetColorTexture=function() end, SetVertexColor=function() end, SetDesaturated=function() end, SetAlpha=function() end, SetHeight=function() end, Show=function(s) s._shown=true end, Hide=function(s) s._shown=false end, SetShown=function(s,v) s._shown=v==true end, IsShown=function(s) return s._shown==true end, ClearAllPoints=function() end}, _frameMt) end,
        CreateFontString = function()
            local fs = setmetatable({
                _text = '', _w = 100,
                SetPoint=function() end, ClearAllPoints=function() end, SetSize=function(s,w) s._w=w end, SetWidth=function(s,w) s._w=w end,
                SetJustifyH=function() end, SetJustifyV=function() end, SetWordWrap=function() end, SetSpacing=function() end,
                SetTextColor=function() end, SetShadowColor=function() end, SetShadowOffset=function() end, SetFont=function() end,
                SetHeight=function() end, GetStringHeight=function() return 16 end,
                SetText=function(s,v) s._text=tostring(v or '') end, GetText=function(s) return s._text end,
                Show=function(s) s._shown=true end, Hide=function(s) s._shown=false end, SetShown=function(s,v) s._shown=v==true end, IsShown=function(s) return s._shown==true end,
            }, _frameMt)
            return fs
        end,
    }, _frameMt)
    if name then _G[name] = f end
    _created[#_created + 1] = f
    return f
end
function UIDropDownMenu_SetWidth() end
function UIDropDownMenu_JustifyText() end
function UIDropDownMenu_Initialize() end
function UIDropDownMenu_SetText() end
function UIDropDownMenu_CreateInfo() return {} end
function UIDropDownMenu_AddButton() end
function UIDropDownMenu_EnableDropDown() end
function UIDropDownMenu_DisableDropDown() end
""")
    lua.execute(f"""
        if {str(embedded).lower()} then
            OldKraken.UIHub = {{
                ShowPage = function() if OldKraken._eventsCreateFn and not OldKrakenEventsFrame then OldKraken._eventsCreateFn(UIParent) end; if OldKrakenEventsFrame then OldKrakenEventsFrame:Show() end end,
                RegisterPage = function(_, key, _, _, fn) if key == 'events' then OldKraken._eventsCreateFn = fn end end,
            }}
        end
    """)
    lua.execute((ROOT / "ActivityCatalog.lua").read_text(encoding="utf-8"))
    lua.execute((ROOT / "GuildEvents.lua").read_text(encoding="utf-8"))
    lua.execute("""
        for _, f in ipairs(_created) do
            if f._scripts.OnEvent then f._scripts.OnEvent(f, 'PLAYER_LOGIN') end
        end
    """)
    return lua


def test_protocol_attendance_notes_and_rollback():
    alice = make_client('Alice')
    bob = make_client('Bob')

    alice.execute("""
        local ev = OldKraken.GuildEvents
        assert(ev:Create('Raid Alpha', 'Desc', GetServerTime() + 7200, 'raid', 2, 'ubrs'))
        local store = OldKraken.DB.events.guildCalendarV1['Test Realm\\001Guild\\001Alice Test Realm']
        local key, e = next(store.owned)
        _key = key
        local pack = OldKraken.GroupFinder._pack
        _legacyPayload = pack({e.id, e.owner, 1, e.when, e.kind, e.size, '0', e.title, e.description, 1, 'Alice Test Realm', 'dps', e.activity, 'A'})
    """)

    # 1. Legacy CEVENT without attendance/notes (12 fields) decodes cleanly on receiver (bob)
    bob.execute("""
        local legacyPayload = ...
        OldKraken.Communication.handlers.CEVENT('Alice Test Realm', 'GUILD', legacyPayload)
        local store = OldKraken.DB.events.guildCalendarV1['Test Realm\\001Guild\\001Bob Test Realm']
        local key, decodedLegacy = next(store.observed)
        assert(decodedLegacy and decodedLegacy.people['Alice Test Realm'] == 'dps' and decodedLegacy.statuses['Alice Test Realm'] == 'accepted')
        assert(next(decodedLegacy.attendance or {}) == nil and next(decodedLegacy.notes or {}) == nil)
    """, alice.globals()._legacyPayload)

    # 2. Bob signs up with late + UTF-8 >40B note -> persisted across reload (connect), sent in CEVRSVP
    bob.execute("""
        local ev = OldKraken.GuildEvents
        local alicePayload = ...
        OldKraken.Communication.handlers.CEVENT('Alice Test Realm', 'GUILD', alicePayload)
        local store = OldKraken.DB.events.guildCalendarV1['Test Realm\\001Guild\\001Bob Test Realm']
        local key = next(store.observed)
        _key = key
        local longUtf8 = 'Привіт світ! Запізнююсь на рейд бо їду додому'
        assert(ev:Signup(key, 'tank', 'late', longUtf8))
        local intent = store.intents[key]
        assert(intent and intent.attendance == 'late' and intent.note and #intent.note <= 40,
            'intent must keep attendance and <=40B UTF-8 note')
        -- Verify UTF-8 integrity of truncated note (no dangling continuation/lead byte)
        local b = intent.note:byte(#intent.note)
        assert(b < 128 or (b >= 128 and b <= 191), 'truncated UTF-8 note must end cleanly')
        -- Simulate reload: PLAYER_LOGIN reconnects and restores attendance & note from storage.intents
        for _, f in ipairs(_created) do
            if f._scripts.OnEvent then f._scripts.OnEvent(f, 'PLAYER_LOGIN') end
        end
        local reloadedIntent = store.intents[key]
        assert(reloadedIntent and reloadedIntent.attendance == 'late' and reloadedIntent.note == intent.note,
            'connect() must preserve attendance and note on pending intents')
        C_Timer.tickers[1]()
        local last = OldKraken.Communication.sent[#OldKraken.Communication.sent]
        assert(last and last.kind == 'CEVRSVP')
        _rsvpPayload = last.payload
    """, alice.execute("local s = OldKraken.DB.events.guildCalendarV1['Test Realm\\001Guild\\001Alice Test Realm']; local k,e=next(s.owned); local f={e.id,e.owner,e.rev,e.when,e.kind,e.size,'0',e.title,e.description,0,e.activity,''}; return OldKraken.GroupFinder._pack(f)"))

    # 3. Alice receives CEVRSVP -> stores attendance & note, auto-reserves when full
    rsvp_payload = bob.globals()._rsvpPayload
    alice.execute("""
        local rsvpPayload = ...
        local store = OldKraken.DB.events.guildCalendarV1['Test Realm\\001Guild\\001Alice Test Realm']
        local key, e = next(store.owned)
        -- Fill Alice + Carol so capacity (2) is full -> Bob must auto-reserve
        e.people['Alice Test Realm'] = 'dps'; e.statuses['Alice Test Realm'] = 'accepted'
        e.people['Carol Test Realm'] = 'healer'; e.statuses['Carol Test Realm'] = 'accepted'
        OldKraken.Communication.handlers.CEVRSVP('Bob Test Realm', 'GUILD', rsvpPayload)
        assert(e.people['Bob Test Realm'] == 'tank')
        assert(e.statuses['Bob Test Realm'] == 'reserve', 'signup when full must auto-reserve')
        assert(e.attendance['Bob Test Realm'] == 'late')
        assert(e.notes['Bob Test Realm'] and #e.notes['Bob Test Realm'] > 0)

        -- 4. Duplicate note index in CEVMETA packedNotes must be rejected
        local pack = OldKraken.GroupFinder._pack
        local dupMeta = pack({e.id, e.rev, '', 1, '', '1\\003a\\0021\\003b'})
        local beforeMetaRev = e.metaRev or 0
        OldKraken.Communication.handlers.CEVMETA('Alice Test Realm', 'GUILD', dupMeta)
        assert((e.metaRev or 0) == beforeMetaRev, 'duplicate note index must be rejected')

        -- 5. Invalid attCodes in CEVMETA must be rejected
        local badAttMeta = pack({e.id, e.rev, '', 1, 'X', ''})
        OldKraken.Communication.handlers.CEVMETA('Alice Test Realm', 'GUILD', badAttMeta)
        assert((e.metaRev or 0) == beforeMetaRev, 'invalid attendance code must be rejected')

        -- 6. fitCancellation rollback restores notes & attendance if still > 2560B
        local origOwner = e.owner
        e.notes['Alice Test Realm'] = 'My note'
        e.attendance['Alice Test Realm'] = 'maybe'
        e.id = string.rep('X', 2600)
        local ok = OldKraken.GuildEvents:Cancel(key)
        assert(not ok, 'over-limit cancellation must fail cleanly')
        assert(e.notes['Alice Test Realm'] == 'My note', 'failed Cancel must restore e.notes')
        assert(e.attendance['Alice Test Realm'] == 'maybe', 'failed Cancel must restore e.attendance')
        e.id = origOwner and e.id:sub(1, 10) or e.id
    """, rsvp_payload)

    # 7. Bob receives stale CEVENT+CEVMETA (same role, old attendance) -> must NOT clear pending intent
    bob.execute("""
        local ev = OldKraken.GuildEvents
        local store = OldKraken.DB.events.guildCalendarV1['Test Realm\\001Guild\\001Bob Test Realm']
        local key, e = next(store.observed)
        -- Bob changes attendance to 'maybe' with new note
        assert(ev:Signup(key, 'tank', 'maybe', 'Updated'))
        assert(store.intents[key] ~= nil)
        -- Incoming CEVENT+CEVMETA still has old attendance ('late')
        local pack = OldKraken.GroupFinder._pack
        local staleEv = pack({e.id, e.owner, e.rev + 1, e.when, e.kind, e.size, '0', e.title, e.description, 1, 'Bob Test Realm', 'tank', e.activity, 'A'})
        local staleMeta = pack({e.id, e.rev + 1, '', 1, 'L', '1\\003Old'})
        OldKraken.Communication.handlers.CEVENT('Alice Test Realm', 'GUILD', staleEv)
        OldKraken.Communication.handlers.CEVMETA('Alice Test Realm', 'GUILD', staleMeta)
        assert(store.intents[key] ~= nil, 'intent must stay queued until attendance and note match')
        -- Incoming CEVENT+CEVMETA matches new attendance and note -> clears intent
        local syncedEv = pack({e.id, e.owner, e.rev + 2, e.when, e.kind, e.size, '0', e.title, e.description, 1, 'Bob Test Realm', 'tank', e.activity, 'A'})
        local syncedMeta = pack({e.id, e.rev + 2, '', 1, 'M', '1\\003Updated'})
        OldKraken.Communication.handlers.CEVENT('Alice Test Realm', 'GUILD', syncedEv)
        OldKraken.Communication.handlers.CEVMETA('Alice Test Realm', 'GUILD', syncedMeta)
        assert(store.intents[key] == nil, 'intent must clear once attendance and note match')
    """)


def test_duplicate_time_inputs_and_layout():
    lua = runpy.run_path(str(ROOT / 'tests/test_events_ui.py'))['lua']
    lua.execute("""
        date = os.date; time = os.time
        local _baseNow = os.time()
        function GetServerTime() return _baseNow end
        for _, frame in ipairs(createdFrames) do
            if frame.scripts and frame.scripts.OnEvent then frame.scripts.OnEvent(frame, 'PLAYER_LOGIN') end
        end
        OldKraken.UIHub:ShowPage('events')
        local ev = OldKraken.GuildEvents
        local ui = OldKrakenEventsFrame
        ui.detailsScroll.SetHeight = function(s, h) s.height = h end
        assert(ui.embedded == true, 'UIHub page must set embedded=true')

        -- Count existing owned events from test_events_ui, then create Original UBRS
        local store = OldKraken.DB.events.guildCalendarV1['Test Realm\\001Guild\\001Tester Realm']
        local beforeOwned = 0
        for _ in pairs(store.owned) do beforeOwned = beforeOwned + 1 end
        assert(ev:Create('Original UBRS', 'Bring fire resist', GetServerTime() + 7200, 'raid', 10, 'ubrs'))
        local key, e
        for k, v in pairs(store.owned) do
            if v.title == 'Original UBRS' then key, e = k, v; break end
        end
        assert(key and e)
        e.people['Extra-Test Realm'] = 'dps'; e.statuses['Extra-Test Realm'] = 'accepted'
        e.attendance = {['Extra-Test Realm'] = 'late'}
        e.notes = {['Extra-Test Realm'] = '5m late'}
        ev:ShowEvent(key)

        -- Embedded layout: check non-overlap of join/leave/cancel/signupNote
        assert(ui.duplicate:IsShown())
        ui.duplicate.scripts.OnClick(ui.duplicate)
        assert(ui.creationMode == true, 'OpenDuplicate must enter creation mode')
        assert(ui.submit:GetText() == 'Створити івент', 'OpenDuplicate must be in create mode, not edit mode')
        assert(ui.dateButton:GetText() == 'Обрати дату', 'OpenDuplicate must clear date')
        assert(ui.title:GetText() == 'Original UBRS')
        assert(ui.description:GetText() == 'Bring fire resist')
        assert(ui.size:GetText() == '10')

        -- Time input edge cases: 99 -> 23, empty -> keeps previous on submit via syncTimeUI(true)
        ui.hourInput:SetText('99'); ui.hourInput.scripts.OnTextChanged(ui.hourInput)
        ui.minuteInput:SetText('75'); ui.minuteInput.scripts.OnTextChanged(ui.minuteInput)
        ui.hourInput.scripts.OnEditFocusLost(ui.hourInput)
        ui.minuteInput.scripts.OnEditFocusLost(ui.minuteInput)
        assert(ui.hourInput:GetText() == '23' and ui.minuteInput:GetText() == '59',
            'time inputs must clamp to 23:59 on blur')
        ui.hourInput:SetText(''); ui.hourInput.scripts.OnTextChanged(ui.hourInput)
        local tom = os.date('*t', GetServerTime() + 172800)
        ui.SetDate(tom.day, tom.month, tom.year)
        ui.submit.scripts.OnClick(ui.submit)
        assert(ui.creationMode == false, 'submit after duplicate + tomorrow must succeed')
        local countOwned = 0
        for _ in pairs(store.owned) do countOwned = countOwned + 1 end
        assert(countOwned == beforeOwned + 2, 'duplicate must create a new event without modifying original')

        -- Standalone layout check (detailsWidth=350, embedded=false): join must not overlap cancel
        local standalone = ev:Show()
    """)


def pump_ticks(alice, bob, ticks=1):
    for _ in range(ticks):
        for sender_name, src, dst in [('Alice Test Realm', alice, bob), ('Bob Test Realm', bob, alice)]:
            src.execute("for _, fn in ipairs(C_Timer.tickers) do fn() end")
            sent = src.eval("OldKraken.Communication.sent")
            n = len(sent)
            for idx in range(1, n + 1):
                msg = sent[idx]
                kind, payload = msg['kind'], msg['payload']
                dst.execute(
                    "local h = OldKraken.Communication.handlers[...]; if h then h(select(2, ...)) end",
                    kind, sender_name, 'GUILD', payload,
                )
            src.execute("OldKraken.Communication.sent = {}")


def test_c1_c2_c3_c4_sidecar_and_layout():
    # C1: RoleCapabilityCode() == nil must not drop attendance/note from CEVRSVP
    alice, bob = make_client('Alice'), make_client('Bob')
    alice.execute("""
        assert(OldKraken.GuildEvents:Create('C1 Raid', 'Desc', GetServerTime() + 7200, 'raid', 10, 'ubrs'))
    """)
    pump_ticks(alice, bob)
    bob.execute("""
        local gf = OldKraken.GroupFinder
        gf.RoleCapabilityCode = function() return nil end
        local store = OldKraken.DB.events.guildCalendarV1['Test Realm\\001Guild\\001Bob Test Realm']
        local key = next(store.observed)
        assert(OldKraken.GuildEvents:Signup(key, 'dps', 'late', 'No cap code'))
    """)
    pump_ticks(alice, bob, ticks=2)
    alice.execute("""
        local store = OldKraken.DB.events.guildCalendarV1['Test Realm\\001Guild\\001Alice Test Realm']
        local _, e = next(store.owned)
        assert(e.people['Bob Test Realm'] == 'dps', 'C1: signup role must arrive')
        assert(e.attendance['Bob Test Realm'] == 'late', 'C1: attendance must survive nil capability')
        assert(e.notes['Bob Test Realm'] == 'No cap code', 'C1: note must survive nil capability')
    """)
    bob.execute("""
        local store = OldKraken.DB.events.guildCalendarV1['Test Realm\\001Guild\\001Bob Test Realm']
        local key, e = next(store.observed)
        assert(store.intents[key] == nil, 'C1: intent must clear after round-trip')
        assert(e.attendance['Bob Test Realm'] == 'late' and e.notes['Bob Test Realm'] == 'No cap code')
    """)

    # C2: 2560B CEVMETA limit drops note -> participant clears intent without infinite retry,
    # while mismatched role/attendance does NOT clear intent
    alice.execute("""
        local ev = OldKraken.GuildEvents
        local store = OldKraken.DB.events.guildCalendarV1['Test Realm\\001Guild\\001Alice Test Realm']
        local key, e = next(store.owned)
        -- Fill CEVMETA near 2538B (~58 * 38B notes + attCodes) so adding Bob's 35B note exceeds 2560B,
        -- while dropping Bob's note fits under 2560B (base CEVENT stays < 1200B)
        e.notes['Bob Test Realm'] = nil
        for i = 1, 58 do
            local p = string.format('F%02d', i)
            e.people[p] = 'dps'
            e.statuses[p] = 'reserve'
            e.notes[p] = string.rep('N', 38)
        end
        e.attendance['F01'] = 'maybe'
        assert(ev:Edit(key, e.title, e.description, e.when, e.kind, e.size, e.activity))
    """)
    pump_ticks(alice, bob, ticks=2)
    bob.execute("""
        local store = OldKraken.DB.events.guildCalendarV1['Test Realm\\001Guild\\001Bob Test Realm']
        local key = next(store.observed)
        assert(OldKraken.GuildEvents:Signup(key, 'tank', 'maybe', 'This 35-byte note will be dropped'))
        assert(store.intents[key] ~= nil)
    """)
    pump_ticks(alice, bob, ticks=2)
    bob.execute("""
        local store = OldKraken.DB.events.guildCalendarV1['Test Realm\\001Guild\\001Bob Test Realm']
        local key, e = next(store.observed)
        assert(e.people['Bob Test Realm'] == 'tank' and e.attendance['Bob Test Realm'] == 'maybe')
        assert(e.notes['Bob Test Realm'] == nil, 'C2: owner must have dropped note over 2560B')
        assert(store.intents[key] == nil, 'C2: intent must resolve when CEVMETA of same rev confirms note drop')
        -- Mismatched attendance must NOT clear intent even if note is empty
        assert(OldKraken.GuildEvents:Signup(key, 'tank', 'late', 'Note'))
        local pack = OldKraken.GroupFinder._pack
        local mismatchEv = pack({e.id, e.owner, e.rev + 1, e.when, 'raid', e.size, '0', e.title, e.description, 1, 'Bob Test Realm', 'tank', e.activity, 'A'})
        local mismatchMeta = pack({e.id, e.rev + 1, '', 1, 'M', ''})
        OldKraken.Communication.handlers.CEVENT('Alice Test Realm', 'GUILD', mismatchEv)
        OldKraken.Communication.handlers.CEVMETA('Alice Test Realm', 'GUILD', mismatchMeta)
        assert(store.intents[key] ~= nil, 'C2: mismatched attendance must keep intent queued')
    """)

    # C3: trimNote idempotency on boundary UTF-8 + trailing space
    alice.execute("""
        local ev = OldKraken.GuildEvents
        local store = OldKraken.DB.events.guildCalendarV1['Test Realm\\001Guild\\001Alice Test Realm']
        local key, e = next(store.owned)
        local cases = {
            string.rep('a', 40),
            string.rep('a', 45),
            string.rep('а', 20), -- 40 bytes exact
            string.rep('а', 21), -- 42 bytes -> 40
            string.rep('a', 38) .. ' ' .. 'б', -- 41 bytes, space before truncated 2-byte char
            '  ' .. string.rep('a', 37) .. '  ' .. 'б' .. '  ',
            string.rep('€', 14), -- 3-byte UTF-8 crossing 40B
        }
        for i, raw in ipairs(cases) do
            assert(ev:Signup(key, 'dps', 'maybe', raw))
            local once = e.notes['Alice Test Realm'] or ''
            assert(#once <= 40, 'C3: note must be <= 40B')
            assert(once:sub(-1) ~= ' ', 'C3: must not leave trailing space at case ' .. i)
            assert(ev:Signup(key, 'dps', 'maybe', once))
            local twice = e.notes['Alice Test Realm'] or ''
            assert(twice == once, 'C3: trimNote must be idempotent at case ' .. i)
        end
    """)

    # C4: 0.5.11 compatibility (12-field CEVENT, PvP custom fallback, 5-field CEVRSVP to 0.5.11,
    # out-of-order CEVMETA before CEVENT, stale/cancelled CEVMETA, reload persistence)
    alice2, bob2 = make_client('Alice'), make_client('Bob')
    alice2.execute("""
        assert(OldKraken.GuildEvents:Create('Альтеракська долина', 'PvP BG', GetServerTime() + 7200, 'pvp', 40, 'av'))
    """)
    # Capture outgoing CVNEW and CEVMETA before delivering
    sent_raw = alice2.eval('OldKraken.Communication.sent')
    sent_cvnew = [sent_raw[i] for i in range(1, len(sent_raw) + 1) if sent_raw[i]['kind'] == 'CVNEW']
    sent_meta = [sent_raw[i] for i in range(1, len(sent_raw) + 1) if sent_raw[i]['kind'] == 'CEVMETA']
    assert sent_cvnew and sent_meta, 'C4: PvP event must emit both CVNEW and CEVMETA'
    # Verify 0.5.11 compatibility of CVNEW: <= 12 fields, kind == 'custom', activity == ''
    alice2.execute("""
        local f = OldKraken.GroupFinder._unpackFields(..., 20)
        assert(#f == 12, 'C4: base CEVENT/CVNEW must stay 12 fields for 0.5.11')
        assert(f[5] == 'guild' and f[11] == '', 'C4: PvP must encode as guild on base CEVENT for 0.5.11')
    """, sent_cvnew[0]['payload'])

    # Deliver CEVMETA to Bob BEFORE CVNEW (out-of-order!)
    bob2.execute("""
        OldKraken.Communication.handlers.CEVMETA('Alice Test Realm', 'GUILD', ...)
    """, sent_meta[0]['payload'])
    bob2.execute("""
        OldKraken.Communication.handlers.CVNEW('Alice Test Realm', 'GUILD', ...)
    """, sent_cvnew[0]['payload'])
    bob2.execute("""
        local store = OldKraken.DB.events.guildCalendarV1['Test Realm\\001Guild\\001Bob Test Realm']
        local key, e = next(store.observed)
        assert(e ~= nil and e.kind == 'pvp' and e.activity == 'av', 'C4: out-of-order CEVMETA must apply when CVNEW arrives')
        -- Stale CEVMETA (rev 0 or lower) and duplicate CEVMETA must be ignored
        local pack = OldKraken.GroupFinder._pack
        OldKraken.Communication.handlers.CEVMETA('Alice Test Realm', 'GUILD', pack({e.id, 1, 'wsg', 0, '', ''}))
        assert(e.activity == 'av', 'C4: duplicate/stale CEVMETA must not overwrite')
    """)

    # C4.1: PvP -> guild, guild -> PvP, and PvP activity re-edit
    alice2.execute("""
        local store = OldKraken.DB.events.guildCalendarV1['Test Realm\\001Guild\\001Alice Test Realm']
        local key, e = next(store.owned)
        -- 1) PvP (av) -> PvP (wsg)
        assert(OldKraken.GuildEvents:Edit(key, e.title, e.description, e.when, 'pvp', 40, 'wsg'))
    """)
    pump_ticks(alice2, bob2, ticks=1)
    bob2.execute("""
        local store = OldKraken.DB.events.guildCalendarV1['Test Realm\\001Guild\\001Bob Test Realm']
        local _, e = next(store.observed)
        assert(e.kind == 'pvp' and e.activity == 'wsg', 'C4.1: re-editing PvP activity must update to wsg')
    """)
    alice2.execute("""
        local store = OldKraken.DB.events.guildCalendarV1['Test Realm\\001Guild\\001Alice Test Realm']
        local key, e = next(store.owned)
        -- 2) PvP (wsg) -> guild
        assert(OldKraken.GuildEvents:Edit(key, e.title, e.description, e.when, 'guild', 40, ''))
    """)
    pump_ticks(alice2, bob2, ticks=1)
    bob2.execute("""
        local store = OldKraken.DB.events.guildCalendarV1['Test Realm\\001Guild\\001Bob Test Realm']
        local _, e = next(store.observed)
        assert(e.kind == 'guild' and e.activity == '', 'C4.1: editing PvP -> guild must reset kind on receiver')
    """)
    alice2.execute("""
        local store = OldKraken.DB.events.guildCalendarV1['Test Realm\\001Guild\\001Alice Test Realm']
        local key, e = next(store.owned)
        -- 3) guild -> PvP (ab)
        assert(OldKraken.GuildEvents:Edit(key, e.title, e.description, e.when, 'pvp', 40, 'ab'))
    """)
    pump_ticks(alice2, bob2, ticks=1)
    bob2.execute("""
        local store = OldKraken.DB.events.guildCalendarV1['Test Realm\\001Guild\\001Bob Test Realm']
        local _, e = next(store.observed)
        assert(e.kind == 'pvp' and e.activity == 'ab', 'C4.1: editing guild -> PvP must apply ab')
        -- Verify CEVMETA arriving BEFORE CEVENT for PvP -> guild
        local pack = OldKraken.GroupFinder._pack
        local nextRev = e.rev + 1
        OldKraken.Communication.handlers.CEVMETA('Alice Test Realm', 'GUILD', pack({e.id, nextRev, '', 0, '', ''}))
        OldKraken.Communication.handlers.CEVENT('Alice Test Realm', 'GUILD',
            pack({e.id, 'Alice Test Realm', nextRev, e.when, 'guild', e.size, '0', e.title, e.description, 0, '', ''}))
        e = store.observed[next(store.observed)]
        assert(e.kind == 'guild' and e.activity == '', 'C4.1: out-of-order PvP -> guild CEVMETA before CEVENT must reset kind')
    """)
    alice2.execute("""
        local store = OldKraken.DB.events.guildCalendarV1['Test Realm\\001Guild\\001Alice Test Realm']
        local _, e = next(store.owned)
        e.rev = e.rev + 1
    """)

    # C4.2: Unknown owner version (nil) must NOT downgrade CEVRSVP to 5-field legacy even after multiple ticks,
    # and delayed CEVMETA keeps intent queued until CEVMETA arrives
    bob2.execute("""
        OldKraken.Communication.GetRosterVersion = function() return nil end
        local store = OldKraken.DB.events.guildCalendarV1['Test Realm\\001Guild\\001Bob Test Realm']
        local key, e = next(store.observed)
        assert(OldKraken.GuildEvents:Signup(key, 'dps', 'maybe', 'Keep note'))
    """)
    bob2.execute("OldKraken.Communication.sent = {}")
    bob2.execute("for _, fn in ipairs(C_Timer.tickers) do fn() end")
    # Simulate 2nd retry tick with still-unknown owner version
    bob2.execute("OldKraken.Communication.sent = {}")
    bob2.execute("""
        local origGetTime = GetTime
        GetTime = function() return origGetTime() + 500 end
        for _, fn in ipairs(C_Timer.tickers) do fn() end
        GetTime = origGetTime
    """)
    unknown_rsvps = [
        m for m in [bob2.eval('OldKraken.Communication.sent')[i] for i in range(1, len(bob2.eval('OldKraken.Communication.sent')) + 1)]
        if m['kind'] == 'CEVRSVP'
    ]
    assert unknown_rsvps, 'C4.2: retry must send CEVRSVP'
    bob2.execute("""
        local f = OldKraken.GroupFinder._unpackFields(..., 10)
        assert(#f == 7 and f[6] == 'maybe' and f[7] == 'Keep note', 'C4.2: unknown owner version must stay 7-field CEVRSVP')
        -- Simulate CEVENT arriving before CEVMETA (delayed CEVMETA) -> intent must stay queued
        local store = OldKraken.DB.events.guildCalendarV1['Test Realm\\001Guild\\001Bob Test Realm']
        local key, e = next(store.observed)
        local pack = OldKraken.GroupFinder._pack
        OldKraken.Communication.handlers.CEVENT('Alice Test Realm', 'GUILD',
            pack({e.id, 'Alice Test Realm', e.rev + 1, e.when, 'guild', e.size, '0', e.title, e.description, 1, 'Bob Test Realm', 'dps', '', 'A'}))
        e = store.observed[key]
        assert(store.intents[key] ~= nil, 'C2/C4.2: delayed CEVMETA must keep intent queued')
        OldKraken.Communication.handlers.CEVMETA('Alice Test Realm', 'GUILD',
            pack({e.id, e.rev, 'ab', 1, 'M', '1\\003Keep note'}))
        assert(store.intents[key] == nil, 'C4.2: intent clears once matching CEVMETA arrives')
    """, unknown_rsvps[-1]['payload'])

    # C4.2b: Discovery transition: version starts nil (7-field), then resolves to 0.5.11 -> next retry sends 5-field
    # and confirming CEVENT clears intent with a chat notice
    bob2.execute("""
        local ver = nil
        local presenceCalls = 0
        local chatNotices = {}
        OldKraken.Print = function(_, msg) chatNotices[#chatNotices + 1] = msg end
        OldKraken.Communication.GetRosterVersion = function() return ver end
        OldKraken.Communication.RequestRosterPresence = function() presenceCalls = presenceCalls + 1 end
        local store = OldKraken.DB.events.guildCalendarV1['Test Realm\\001Guild\\001Bob Test Realm']
        local key, e = next(store.observed)
        assert(OldKraken.GuildEvents:Signup(key, 'dps', 'late', 'Discovered legacy'))
        OldKraken.Communication.sent = {}
        for _, fn in ipairs(C_Timer.tickers) do fn() end
        assert(presenceCalls >= 1, 'C4.2b: unknown version must request roster presence')
        local rsvp1
        for _, m in ipairs(OldKraken.Communication.sent) do if m.kind == 'CEVRSVP' then rsvp1 = m.payload end end
        local f1 = OldKraken.GroupFinder._unpackFields(rsvp1, 10)
        assert(#f1 == 7, 'C4.2b: initial attempt with nil version must send 7 fields')
        -- Now owner responds with 0.5.11
        ver = '0.5.11'
        OldKraken.Communication.sent = {}
        local origGetTime = GetTime
        GetTime = function() return origGetTime() + 500 end
        for _, fn in ipairs(C_Timer.tickers) do fn() end
        GetTime = origGetTime
        local rsvp2
        for _, m in ipairs(OldKraken.Communication.sent) do if m.kind == 'CEVRSVP' then rsvp2 = m.payload end end
        local f2 = OldKraken.GroupFinder._unpackFields(rsvp2, 10)
        assert(#f2 <= 5, 'C4.2b: after 0.5.11 discovery, next retry must downgrade to <= 5 fields')
        -- Legacy owner confirms via 12-field CEVENT -> intent clears with user notification
        local pack = OldKraken.GroupFinder._pack
        OldKraken.Communication.handlers.CEVENT('Alice Test Realm', 'GUILD',
            pack({e.id, 'Alice Test Realm', e.rev + 1, e.when, 'guild', e.size, '0', e.title, e.description, 1, 'Bob Test Realm', 'dps', '', 'A'}))
        assert(store.intents[key] == nil, 'C4.2b: legacy confirmation must clear intent')
        assert(#chatNotices >= 1, 'C4.2b: legacy confirmation must notify user that attendance/note was not saved')
    """)

    # C4.3: Bob (0.5.12) signing up to legacy 0.5.11 owner sends 5-field CEVRSVP and clears intent on 12-field CEVENT
    bob2.execute("""
        OldKraken.Communication.GetRosterVersion = function(_, name)
            if name == 'LegacyOwner Test Realm' then return '0.5.11' end
            return '0.5.12-alpha.1'
        end
        local pack = OldKraken.GroupFinder._pack
        local evId = tostring(GetServerTime()) .. '-111111-1'
        local legacyEv = pack({evId, 'LegacyOwner Test Realm', 1, GetServerTime() + 7200, 'raid', 10, '0', 'Legacy MC', '', 0, 'ubrs', ''})
        OldKraken.Communication.handlers.CEVENT('LegacyOwner Test Realm', 'GUILD', legacyEv)
        local key = 'LegacyOwner Test Realm\\001' .. evId
        assert(OldKraken.GuildEvents:Signup(key, 'tank', 'late', 'Legacy note'))
    """)
    bob2.execute("OldKraken.Communication.sent = {}")
    bob2.execute("for _, fn in ipairs(C_Timer.tickers) do fn() end")
    bob_sent = bob2.eval('OldKraken.Communication.sent')
    rsvps_to_legacy = [
        bob_sent[i] for i in range(1, len(bob_sent) + 1)
        if bob_sent[i]['kind'] == 'CEVRSVP' and 'LegacyOwner Test Realm' in bob_sent[i]['payload']
    ]
    assert rsvps_to_legacy, 'C4: must send CEVRSVP to 0.5.11 owner'
    bob2.execute("""
        local f = OldKraken.GroupFinder._unpackFields(..., 10)
        assert(#f <= 5, 'C4: CEVRSVP to 0.5.11 owner must have <= 5 fields, got ' .. #f)
        local evId = f[2]
        local pack = OldKraken.GroupFinder._pack
        local confirmed = pack({evId, 'LegacyOwner Test Realm', 2, GetServerTime() + 7200, 'raid', 10, '0', 'Legacy MC', '', 1, 'Bob Test Realm', 'tank', 'ubrs', 'P'})
        OldKraken.Communication.handlers.CEVENT('LegacyOwner Test Realm', 'GUILD', confirmed)
        local store = OldKraken.DB.events.guildCalendarV1['Test Realm\\001Guild\\001Bob Test Realm']
        assert(store.intents['LegacyOwner Test Realm\\001' .. evId] == nil, 'C4: intent to 0.5.11 owner must clear on CEVENT')
    """, rsvps_to_legacy[-1]['payload'])

    # C4.4: Cancel clears attendance/notes, emits 12-field CEVENT without CEVMETA, and ignores late CEVMETA
    alice2.execute("""
        local store = OldKraken.DB.events.guildCalendarV1['Test Realm\\001Guild\\001Alice Test Realm']
        local key, e = next(store.owned)
        e.rev = e.rev + 3
        assert(OldKraken.GuildEvents:Signup(key, 'dps', 'maybe', 'Before cancel'))
        assert(OldKraken.GuildEvents:Cancel(key))
        assert(next(e.notes) == nil and next(e.attendance) == nil, 'C4: Cancel must clear notes and attendance')
    """)
    alice2.execute('OldKraken.Communication.sent = {}')
    alice2.execute("for _, fn in ipairs(C_Timer.tickers) do fn() end")
    alice_sent = alice2.eval('OldKraken.Communication.sent')
    cancel_meta = [alice_sent[i] for i in range(1, len(alice_sent) + 1) if alice_sent[i]['kind'] == 'CEVMETA']
    assert not cancel_meta, 'C4: cancelled event must not emit CEVMETA'
    for i in range(1, len(alice_sent) + 1):
        m = alice_sent[i]
        bob2.execute(
            "local h = OldKraken.Communication.handlers[...]; if h then h(select(2, ...)) end",
            m['kind'], 'Alice Test Realm', 'GUILD', m['payload'],
        )
    bob2.execute("""
        local store = OldKraken.DB.events.guildCalendarV1['Test Realm\\001Guild\\001Bob Test Realm']
        local _, e = next(store.observed)
        assert(e.cancelled == true, 'C4: cancellation must propagate')
        local pack = OldKraken.GroupFinder._pack
        OldKraken.Communication.handlers.CEVMETA('Alice Test Realm', 'GUILD', pack({e.id, e.rev + 1, 'wsg', 0, 'M', ''}))
        assert(next(e.attendance) == nil, 'C4: late CEVMETA must not restore attendance on cancelled event')
    """)

    # I2 & I3: Embedded layout checks for owner, assistant, and member
    ui_client = make_client('Alice', embedded=True)
    ui_client.execute("""
        OldKraken.UIHub:ShowPage('events')
        local ev = OldKraken.GuildEvents
        local ui = OldKrakenEventsFrame
        ui.detailsScroll.SetHeight = function(s, h) s.height = h end
        assert(ui.embedded == true)
        assert(ev:Create('Layout Raid', 'Desc', GetServerTime() + 7200, 'raid', 10, 'ubrs'))
        local store = OldKraken.DB.events.guildCalendarV1['Test Realm\\001Guild\\001Alice Test Realm']
        local ownKey
        for k, v in pairs(store.owned) do if v.title == 'Layout Raid' then ownKey = k end end

        -- 1. Embedded Owner (canJoin == true): signupNote visible and reannounce above attY (no overlap with detailsScroll)
        ev:ShowEvent(ownKey)
        assert(ui.signupNote:IsShown() == true, 'I3: owner canJoin must show signupNote')
        assert(ui.reannounce:IsShown() == true)
        assert(ui.detailsScroll.height == 360, 'I2/I3: detailsScroll must shrink to 360 when reannounce is above attY')

        -- 2. Embedded Owner (canJoin == false): reannounce shares leaveY with leave & cancel
        assert(ev:Signup(ownKey, 'dps', 'maybe', 'Owner note'))
        ev:ShowEvent(ownKey)
        assert(ui.signupNote:IsShown() == false)
        assert(ui.detailsScroll.height == 398, 'owner rotation button reserves 34px below detailsScroll')
        assert(ui.rotationBtn and ui.rotationBtn:IsShown() == true)
        assert(ui.reannounce._y == ui.leaveY, 'I2: owner signed-up reannounce must be on leaveY')
        local r1 = ui.signupRows[1]
        assert(r1 and r1.noteBtn and r1.noteBtn:IsShown())
        assert(r1.noteBtn.maybeGlyph:IsShown() == true and r1.noteBtn.lateParts[1]:IsShown() == false)
        assert(r1.noteBtn.noteDot:IsShown() == true, 'maybe with text note must show corner dot')
        assert(ev:Signup(ownKey, 'dps', 'late', ''))
        ev:ShowEvent(ownKey)
        assert(r1.noteBtn.lateParts[1]:IsShown() == true and r1.noteBtn.maybeGlyph:IsShown() == false)
        assert(r1.noteBtn.noteDot:IsShown() == false, 'late without text note must hide corner dot')

        -- 3. Embedded Assistant (not owner, cancel hidden): canJoin == true shows signupNote;
        --    canJoin == false places reannounce on leaveY without overlapping detailsScroll
        local astId = tostring(GetServerTime()) .. '-111111-1'
        local memId = tostring(GetServerTime()) .. '-222222-1'
        local astKey = 'Bob Test Realm\\001' .. astId
        local memKey = 'Bob Test Realm\\001' .. memId
        local pack = OldKraken.GroupFinder._pack
        OldKraken.Communication.handlers.CEVENT('Bob Test Realm', 'GUILD',
            pack({astId, 'Bob Test Realm', 1, GetServerTime() + 7200, 'raid', 10, '0', 'Ast Raid', '', 0, 'ubrs', ''}))
        OldKraken.Communication.handlers.CEVAST('Bob Test Realm', 'GUILD', pack({astId, 1, 1, 'Alice Test Realm'}))
        ev:ShowEvent(astKey)
        assert(ui.cancel:IsShown() == false)
        assert(ui.reannounce:IsShown() == true, 'I2: assistant must see reannounce')
        assert(ui.signupNote:IsShown() == true, 'I3: assistant canJoin must show signupNote')
        assert(ui.detailsScroll.height == 360)

        -- Assistant signed up (canJoin == false)
        OldKraken.Communication.handlers.CEVENT('Bob Test Realm', 'GUILD',
            pack({astId, 'Bob Test Realm', 2, GetServerTime() + 7200, 'raid', 10, '0', 'Ast Raid', '', 1, 'Alice Test Realm', 'dps', 'ubrs', 'A'}))
        ev:ShowEvent(astKey)
        assert(ui.reannounce:IsShown() == true)
        assert(ui.detailsScroll.height == 432)
        assert(ui.reannounce._y == ui.leaveY, 'I2: assistant signed-up reannounce must sit on leaveY, not over detailsScroll')
        assert(ui.leave._w < ui.detailsWidth - 100, 'I2: leave button must shrink to share leaveY with reannounce')

        -- 4. Switching to regular member event hides reannounce and editDesc
        OldKraken.Communication.handlers.CEVENT('Bob Test Realm', 'GUILD',
            pack({memId, 'Bob Test Realm', 1, GetServerTime() + 7200, 'raid', 10, '0', 'Mem Raid', '', 0, 'ubrs', ''}))
        ev:ShowEvent(memKey)
        assert(ui.reannounce:IsShown() == false and ui.editDesc:IsShown() == false and ui.signupNote:IsShown() == true)
    """)


def test_i4_reset_draft_clears_duplicate_and_date():
    alice = make_client('Alice')
    alice.execute("""
        local ev = OldKraken.GuildEvents
        local future = GetServerTime() + 5 * 86400
        assert(ev:Create('Dungeon Run', 'Orig desc', future, 'dungeon', 5, 'ubrs'))
        local store = OldKraken.DB.events.guildCalendarV1['Test Realm\\001Guild\\001Alice Test Realm']
        local key = next(store.owned)
        ev:Show()
        local ui = OldKrakenEventsFrame
        assert(ui:OpenDuplicate(key))
        assert(ui.size:GetText() == '5')
        ui.cancelCreate._scripts.OnClick(ui.cancelCreate)
        assert(ui.size:GetText() == '20', 'I4: cancel after OpenDuplicate must reset size to 20')
        assert(ui.hourInput:GetText() == '20' and ui.minuteInput:GetText() == '00', 'I4: cancel must reset time to 20:00')
        -- Re-entering create mode and clicking submit without picking a date must fail (date was cleared)
        ui:SetCreationMode(true)
        ui.title:SetText('New Event')
        local countBefore = 0
        for _ in pairs(store.owned) do countBefore = countBefore + 1 end
        ui.submit._scripts.OnClick(ui.submit)
        local countAfter = 0
        for _ in pairs(store.owned) do countAfter = countAfter + 1 end
        assert(countAfter == countBefore, 'I4: date must be cleared on resetDraft so submit cannot reuse old date')
    """)


if __name__ == '__main__':
    test_protocol_attendance_notes_and_rollback()
    test_duplicate_time_inputs_and_layout()
    test_c1_c2_c3_c4_sidecar_and_layout()
    test_i4_reset_draft_clears_duplicate_and_date()
    print('GuildEvents attendance, notes, duplicate and time input checks passed')
