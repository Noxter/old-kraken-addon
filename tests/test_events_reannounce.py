from pathlib import Path
from lupa.lua51 import LuaRuntime

ROOT = Path(__file__).resolve().parents[1]


def _to_py(v):
    if hasattr(v, 'items'):
        return {k: _to_py(val) for k, val in v.items()}
    return v


def _to_lua(lua, v):
    if isinstance(v, dict):
        return lua.table_from({k: _to_lua(lua, val) for k, val in v.items()})
    return v


def make_client(name, roster_state, initial_events=None, now_ts=1700000000):
    lua = LuaRuntime(unpack_returned_tuples=True)
    lua.globals()._char_name = name
    lua.globals()._py_roster = lua.table_from([lua.table_from([n, o]) for n, o in roster_state])
    lua.globals()._initial_events = _to_lua(lua, initial_events) if initial_events is not None else None
    lua.globals().now = now_ts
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
function GetGuildInfo() return 'Guild' end
function GetRealmName() return 'Test Realm' end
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
chatOut = {}
chatFail = false
function SendChatMessage(msg, channel)
    if chatFail then error('chat throttled') end
    table.insert(chatOut, {msg=msg, channel=channel})
end
function UIDropDownMenu_SetText(f, t) if f then f.text = t end end
function UIDropDownMenu_SetWidth() end
function UIDropDownMenu_JustifyText() end
function UIDropDownMenu_Initialize(f, fn) if f then f.init = fn end end
function UIDropDownMenu_CreateInfo() return {} end
function UIDropDownMenu_AddButton() end

local methods = {enabled = true}
function methods:SetText(v) self.text = v or '' end
function methods:GetText() return self.text or '' end
function methods:SetSize(w, h) self.width, self.height = w, h end
function methods:SetWidth(w) self.width = w end
function methods:SetHeight(h) self.height = h end
function methods:SetPoint(...) self.points = self.points or {}; table.insert(self.points, {...}) end
function methods:ClearAllPoints() self.points = {} end
function methods:SetScript(ev, fn) self.scripts[ev] = fn end
function methods:HookScript(ev, fn)
    self.hooks[ev] = self.hooks[ev] or {}
    table.insert(self.hooks[ev], fn)
end
function methods:Show() self.shown = true end
function methods:Hide()
    self.shown = false
    for _, fn in ipairs(self.hooks.OnHide or {}) do fn(self) end
end
function methods:SetShown(v) self.shown = not not v end
function methods:IsShown() return self.shown == true end
function methods:Enable() self.enabled = true end
function methods:Disable() self.enabled = false end
function methods:SetEnabled(v) self.enabled = not not v end
function methods:IsEnabled() return self.enabled ~= false end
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


def test_owner_reannounce_cooldown_reload_and_chat_failure():
    roster = [['Alice', True], ['Bob', True], ['Carol', True]]
    alice = make_client('Alice', roster)

    alice.execute("""
        local ev = OldKraken.GuildEvents
        assert(ev:Create('UBRS Raid', 'Desc', now + 7200, 'raid', 10, 'ubrs'))
        local stored = OldKraken.DB.events.guildCalendarV1['Test Realm\\001Guild\\001Alice']
        for k, v in pairs(stored.owned) do _key = k; _ev = v end
        assert(ev:GetReannounceRemaining(_key) == 0)

        -- Failed chat send must NOT start cooldown
        chatFail = true
        local ok, reason = ev:Reannounce(_key)
        assert(not ok and reason ~= nil)
        assert(ev:GetReannounceRemaining(_key) == 0, 'failed chat send must not start cooldown')
        chatFail = false

        -- Missing both SendChatMessage and C_ChatInfo.SendChatMessage must return no_api without starting cooldown
        local origSendChat = SendChatMessage
        SendChatMessage = nil
        local okNoApi, reasonNoApi = ev:Reannounce(_key)
        assert(not okNoApi and reasonNoApi == 'no_api')
        assert(ev:GetReannounceRemaining(_key) == 0, 'missing chat API must not start cooldown')
        SendChatMessage = origSendChat

        -- IsInGuild() == false must block reannounce without starting cooldown
        local origIsInGuild = IsInGuild
        IsInGuild = function() return false end
        local okNoGuild, reasonNoGuild = ev:Reannounce(_key)
        assert(not okNoGuild and reasonNoGuild == 'no_guild')
        assert(ev:GetReannounceRemaining(_key) == 0, 'not in guild must not start cooldown')
        IsInGuild = origIsInGuild

        -- Clear Communication.sent to verify Reannounce sends no addon protocol messages
        OldKraken.Communication.sent = {}
        local ok2 = ev:Reannounce(_key)
        assert(ok2 == true)
        assert(#chatOut == 1 and chatOut[1].channel == 'GUILD')
        local expected = '[Old Kraken] Івент: UBRS Raid · ' .. date('%d.%m %H:%M', _ev.when) .. ' (10 місць) — /okr'
        assert(chatOut[1].msg == expected, 'unexpected chat announcement format: ' .. tostring(chatOut[1].msg))
        assert(#OldKraken.Communication.sent == 0, 'reannounce must not emit addon protocol frames')
        assert(_ev.rev == 1, 'reannounce must not bump event rev')
        assert(ev:GetReannounceRemaining(_key) == 300)

        -- Immediate second reannounce blocked by cooldown
        local ok3, reason3, rem3 = ev:Reannounce(_key)
        assert(not ok3 and reason3 == 'cooldown' and rem3 == 300)
    """)

    # Cooldown must survive /reload
    saved = _to_py(alice.eval("OldKraken.DB.events"))
    alice2 = make_client('Alice', roster, initial_events=saved, now_ts=1700000120)
    alice2.execute("""
        local ev = OldKraken.GuildEvents
        local stored = OldKraken.DB.events.guildCalendarV1['Test Realm\\001Guild\\001Alice']
        for k, _ in pairs(stored.owned) do _key = k end
        assert(ev:GetReannounceRemaining(_key) == 180, 'cooldown must persist across /reload')
        local ok, reason, rem = ev:Reannounce(_key)
        assert(not ok and reason == 'cooldown' and rem == 180)
        -- Advance past 300s -> allowed again
        now = now + 180
        assert(ev:GetReannounceRemaining(_key) == 0)
        assert(ev:Reannounce(_key) == true)
    """)


def test_assistant_permissions_offline_revocation_and_ui():
    roster = [['Alice', True], ['Bob', True], ['Carol', True]]
    alice = make_client('Alice', roster)
    bob = make_client('Bob', roster)
    carol = make_client('Carol', roster)

    alice.execute("""
        local ev = OldKraken.GuildEvents
        assert(ev:Create('Onyxia', 'Keys', now + 7200, 'raid', 20, 'onyxia'))
        local stored = OldKraken.DB.events.guildCalendarV1['Test Realm\\001Guild\\001Alice']
        for k, _ in pairs(stored.owned) do _key = k end
        assert(ev:AddAssistant(_key, 'Bob'))
        -- Owner reannounces; Bob should still have his own personal cooldown
        assert(ev:Reannounce(_key) == true)
    """)
    flush_from(alice, 'Alice', [bob, carol])

    # Non-assistant Carol cannot reannounce and button is hidden
    carol.execute("""
        local ev = OldKraken.GuildEvents
        local stored = OldKraken.DB.events.guildCalendarV1['Test Realm\\001Guild\\001Carol']
        for k, _ in pairs(stored.observed) do _key = k end
        local ok, reason = ev:Reannounce(_key)
        assert(not ok and reason == 'forbidden')
        ev:Show(); ev:ShowEvent(_key)
        assert(OldKrakenEventsFrame.reannounce and not OldKrakenEventsFrame.reannounce:IsShown(), 'reannounce must be hidden for regular guild members')
    """)

    # Assistant Bob can reannounce while owner is online, and UI updates countdown
    bob.execute("""
        local ev = OldKraken.GuildEvents
        local stored = OldKraken.DB.events.guildCalendarV1['Test Realm\\001Guild\\001Bob']
        for k, _ in pairs(stored.observed) do _key = k end
        ev:Show(); ev:ShowEvent(_key)
        local btn = OldKrakenEventsFrame.reannounce
        assert(btn:IsShown() and btn:IsEnabled() and btn:GetText() == 'Реанонс')
        btn.scripts.OnClick(btn)
        assert(#chatOut == 1)
        assert(btn:IsShown() and not btn:IsEnabled() and btn:GetText() == 'Анонс через 05:00')
        assert(btn.scripts.OnUpdate ~= nil, 'OnUpdate must run while cooldown is active and shown')
        -- Closing the window during active cooldown must clear OnUpdate
        local w = OldKrakenEventsFrame
        w:Hide()
        assert(btn.scripts.OnUpdate == nil, 'OnUpdate must clear when window hides')
        -- Re-open / refresh restores OnUpdate while cooldown is still active
        w:Show(); ev:ShowEvent(_key)
        assert(btn.scripts.OnUpdate ~= nil)
        -- Once cooldown expires, OnUpdate clears itself
        now = now + 300
        btn.scripts.OnUpdate(btn, 0.5)
        assert(btn:IsEnabled() and btn:GetText() == 'Реанонс')
        assert(btn.scripts.OnUpdate == nil, 'OnUpdate must clear when cooldown reaches 0')
    """)

    # Owner goes offline -> assistant reannounce disabled & blocked
    roster[0][1] = False
    bob.globals()._py_roster = bob.table_from([bob.table_from([n, o]) for n, o in roster])
    bob.execute("""
        for _, f in ipairs(createdFrames) do
            if f.scripts and f.scripts.OnEvent then f.scripts.OnEvent(f, 'GUILD_ROSTER_UPDATE') end
        end
        local ok, reason = OldKraken.GuildEvents:Reannounce(_key)
        assert(not ok and reason == 'forbidden')
        local btn = OldKrakenEventsFrame.reannounce
        assert(btn:IsShown() and not btn:IsEnabled(), 'reannounce must disable when owner goes offline')
    """)

    # Owner comes back online, then revokes Bob -> button hides and Reannounce fails
    roster[0][1] = True
    bob.globals()._py_roster = bob.table_from([bob.table_from([n, o]) for n, o in roster])
    bob.execute("""
        for _, f in ipairs(createdFrames) do
            if f.scripts and f.scripts.OnEvent then f.scripts.OnEvent(f, 'GUILD_ROSTER_UPDATE') end
        end
        assert(OldKrakenEventsFrame.reannounce:IsEnabled())
    """)
    alice.execute("assert(OldKraken.GuildEvents:RemoveAssistant(_key, 'Bob'))")
    flush_from(alice, 'Alice', [bob])
    bob.execute("""
        local ok, reason = OldKraken.GuildEvents:Reannounce(_key)
        assert(not ok and reason == 'forbidden')
        assert(not OldKrakenEventsFrame.reannounce:IsShown(), 'reannounce must hide after assistant is revoked')
    """)

    # Past event & cancelled event cannot be reannounced
    alice.execute("""
        local ev = OldKraken.GuildEvents
        local stored = OldKraken.DB.events.guildCalendarV1['Test Realm\\001Guild\\001Alice']
        local evObj = stored.owned[_key]
        now = evObj.when + 1
        assert(not ev:Reannounce(_key), 'past event cannot be reannounced')
        ev:Show(); ev:ShowEvent(_key)
        assert(OldKrakenEventsFrame.reannounce:IsShown() and not OldKrakenEventsFrame.reannounce:IsEnabled())
        now = evObj.when - 100
        assert(ev:Cancel(_key))
        assert(not ev:Reannounce(_key), 'cancelled event cannot be reannounced')
        assert(not OldKrakenEventsFrame.reannounce:IsShown(), 'cancelled event must hide reannounce')
    """)

    # Relayed event cannot be reannounced and button stays hidden
    carol.execute("""
        local ev = OldKraken.GuildEvents
        local relayPayload = OldKraken.GroupFinder._pack({
            'ev-relayed', 'Alice', 1, now + 7200, 'raid', 10, 0, 'Relayed Raid', 'Desc', 0, 'ubrs', ''
        })
        OldKraken.Communication.handlers.CVSTATE('Bob', nil, relayPayload)
        local rKey = 'Alice\\001ev-relayed'
        local okRelayed, reasonRelayed = ev:Reannounce(rKey)
        assert(not okRelayed and reasonRelayed == 'forbidden', 'relayed event must not be reannounced')
        ev:Show(); ev:ShowEvent(rKey)
        assert(not OldKrakenEventsFrame.reannounce:IsShown(), 'reannounce must be hidden for relayed events')
    """)


if __name__ == '__main__':
    test_owner_reannounce_cooldown_reload_and_chat_failure()
    test_assistant_permissions_offline_revocation_and_ui()
    print('GuildEvents reannounce checks passed')
