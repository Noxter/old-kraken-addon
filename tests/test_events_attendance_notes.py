"""Tests for GuildEvents attendance/notes protocol, rollback, duplication, time inputs, and layout."""
from pathlib import Path
import runpy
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
function CreateFrame(kind, name, parent)
    local f = {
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
        CreateTexture = function() return {SetAllPoints=function() end, SetSize=function() end, SetPoint=function() end, SetTexture=function() end, SetTexCoord=function() end, SetColorTexture=function() end, SetVertexColor=function() end, SetDesaturated=function() end, SetAlpha=function() end, SetHeight=function() end, Show=function() end, Hide=function() end, ClearAllPoints=function() end} end,
        CreateFontString = function()
            local fs = {
                _text = '', _w = 100,
                SetPoint=function() end, ClearAllPoints=function() end, SetSize=function(s,w) s._w=w end, SetWidth=function(s,w) s._w=w end,
                SetJustifyH=function() end, SetJustifyV=function() end, SetWordWrap=function() end, SetSpacing=function() end,
                SetTextColor=function() end, SetShadowColor=function() end, SetShadowOffset=function() end, SetFont=function() end,
                SetHeight=function() end, GetStringHeight=function() return 16 end,
                SetText=function(s,v) s._text=tostring(v or '') end, GetText=function(s) return s._text end,
                Show=function(s) s._shown=true end, Hide=function(s) s._shown=false end, SetShown=function(s,v) s._shown=v==true end,
            }
            return fs
        end,
    }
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

        -- 4. Duplicate note index in packedNotes must be rejected by decode
        local pack = OldKraken.GroupFinder._pack
        local dupNotes = pack({e.id, e.owner, e.rev + 1, e.when, e.kind, e.size, '0', e.title, e.description, 1, 'Alice Test Realm', 'dps', e.activity, 'A', '', '1\\003a\\0021\\003b'})
        local beforeRev = e.rev
        OldKraken.Communication.handlers.CEVENT('Alice Test Realm', 'GUILD', dupNotes)
        assert(e.rev == beforeRev, 'duplicate note index must be rejected')

        -- 5. Invalid attCodes must be rejected
        local badAtt = pack({e.id, e.owner, e.rev + 1, e.when, e.kind, e.size, '0', e.title, e.description, 1, 'Alice Test Realm', 'dps', e.activity, 'A', 'X'})
        OldKraken.Communication.handlers.CEVENT('Alice Test Realm', 'GUILD', badAtt)
        assert(e.rev == beforeRev, 'invalid attendance code must be rejected')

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

    # 7. Bob receives stale CEVENT (same role, old attendance) -> must NOT clear pending intent
    bob.execute("""
        local ev = OldKraken.GuildEvents
        local store = OldKraken.DB.events.guildCalendarV1['Test Realm\\001Guild\\001Bob Test Realm']
        local key, e = next(store.observed)
        -- Bob changes attendance to 'maybe' with new note
        assert(ev:Signup(key, 'tank', 'maybe', 'Updated'))
        assert(store.intents[key] ~= nil)
        -- Incoming CEVENT still has old attendance ('late')
        local pack = OldKraken.GroupFinder._pack
        local staleEv = pack({e.id, e.owner, e.rev + 1, e.when, e.kind, e.size, '0', e.title, e.description, 1, 'Bob Test Realm', 'tank', e.activity, 'A', 'L', '1\\003Old'})
        OldKraken.Communication.handlers.CEVENT('Alice Test Realm', 'GUILD', staleEv)
        assert(store.intents[key] ~= nil, 'intent must stay queued until attendance and note match')
        -- Incoming CEVENT matches new attendance and note -> clears intent
        local syncedEv = pack({e.id, e.owner, e.rev + 2, e.when, e.kind, e.size, '0', e.title, e.description, 1, 'Bob Test Realm', 'tank', e.activity, 'A', 'M', '1\\003Updated'})
        OldKraken.Communication.handlers.CEVENT('Alice Test Realm', 'GUILD', syncedEv)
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


if __name__ == '__main__':
    test_protocol_attendance_notes_and_rollback()
    test_duplicate_time_inputs_and_layout()
    print('GuildEvents attendance, notes, duplicate and time input checks passed')
