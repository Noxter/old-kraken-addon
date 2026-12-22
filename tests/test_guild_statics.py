from pathlib import Path
from lupa.lua51 import LuaRuntime

ROOT = Path(__file__).resolve().parents[1]


def make_env(player_name='Noxter', server_time=1700000000, enable_timers=False):
    lua = LuaRuntime(unpack_returned_tuples=True)
    lua.execute(f'''
        local now = {server_time}
        local sentChat = {{}}
        local sentAddon = {{}}
        local rosterOnline = {{ ['Noxter'] = true, ['Лидер'] = true, ['Гравець'] = true }}
        function GetTime() return now end
        function GetServerTime() return now end
        function AdvanceTime(sec) now = now + sec end
        function GetRealmName() return 'Forever' end
        function GetGuildInfo(unit) return 'Old Kraken' end
        function IsInGuild() return true end
        function UnitName(unit) return {player_name!r}, nil end
        function GetNormalizedRealmName() return 'Forever' end
        function GetCVar() return 'Forever' end
        function SendChatMessage(msg, ch) sentChat[#sentChat + 1] = {{ msg = msg, ch = ch }} end
        function GetSentChat() return sentChat end
        function strsplit(sep, str)
            local out = {{}}
            local pos = 1
            while true do
                local s, e = str:find(sep, pos, true)
                if not s then out[#out + 1] = str:sub(pos); break end
                out[#out + 1] = str:sub(pos, s - 1)
                pos = e + 1
            end
            return unpack(out)
        end
        function CreateFrame()
            local f = {{ scripts = {{}} }}
            function f:RegisterEvent() end
            function f:SetScript(ev, fn) self.scripts[ev] = fn end
            function f:Show() end
            function f:Hide() end
            return f
        end
        C_ChatInfo = {{
            RegisterAddonMessagePrefix = function() return true end,
            SendAddonMessage = function(prefix, msg, ch, target)
                sentAddon[#sentAddon + 1] = {{ prefix = prefix, msg = msg, ch = ch, target = target }}
                return true
            end
        }}
        function GetSentAddon() return sentAddon end
        function ClearSentAddon() sentAddon = {{}} end
        OldKraken = {{
            version = '0.5.13-alpha.1',
            name = 'OldKraken',
            _events = {{}},
            On = function(self, name, fn)
                self._events[name] = self._events[name] or {{}}
                table.insert(self._events[name], fn)
            end,
            Fire = function(self, name, ...)
                for _, fn in ipairs(self._events[name] or {{}}) do fn(...) end
            end,
            Print = function() end,
            PrintError = function() end,
            Roster = {{
                members = {{
                    {{ name = 'Noxter', online = true }},
                    {{ name = 'Лидер', online = true }},
                    {{ name = 'Гравець', online = true }},
                    {{ name = 'Офлайн', online = false }},
                }}
            }},
        }}
    ''')
    if enable_timers:
        lua.execute("C_Timer={NewTicker=function(_,fn) applicationTimer=fn end,After=function(_,fn) end}")
    for fname in ('Database.lua', 'Locale.lua', 'Communication.lua', 'GroupFinder.lua', 'GroupFinderChat.lua', 'GuildStatics.lua'):
        lua.execute((ROOT / fname).read_text(encoding='utf-8'))
    lua.execute('''
        -- Unit tests isolate the dormant/active policies explicitly; release defaults
        -- are verified by test_release_policy_configuration_and_effective_floor.
        OldKraken.Communication.COMPATIBILITY_GATE_ENABLED = false
        OldKraken.Communication.GATE_RECEIVER_ENABLED = true
        OldKraken.Communication.GATE_PUBLISHER_ENABLED = false
        OldKraken.Communication.MIN_SUPPORTED_VERSION = nil
        OldKraken.GuildStatics.PROTOCOL_ENFORCEMENT_ENABLED = false
        OldKraken.GuildStatics.MIN_PROTOCOL_VERSION = nil
        OldKraken.GuildStatics.USE_GLOBAL_GATE_FLOOR = false
        OldKraken.Database.Initialize()
        OldKraken.Communication.ready = true
        OldKraken.Communication.presenceGuild = 'Old Kraken'
        OldKraken.Communication.rosterPresence['Лидер-Forever'] = true
        OldKraken.Communication.rosterVersions['Лидер-Forever'] = '0.5.13-alpha.1'
        OldKraken.Communication.rosterPresence['Лідер-Forever'] = true
        OldKraken.Communication.rosterVersions['Лідер-Forever'] = '0.5.13-alpha.1'
        OldKraken.Communication.rosterPresence['Гравець-Forever'] = true
        OldKraken.Communication.rosterVersions['Гравець-Forever'] = '0.5.13-alpha.1'
        OldKraken:Fire('INITIALIZED')
    ''')
    return lua


def test_armory_slug_and_utf8_lower():
    lua = make_env()
    lua.execute('''
        local S = OldKraken.GuildStatics
        local u1 = S:BuildArmoryUrl('Noxter Moon')
        assert(u1 == 'https://worldofwarcraft.blizzard.com/en-us/forever/eu/armory/character/noxter-moon', u1)
        local u2 = S:BuildArmoryUrl('Попеляста казка')
        assert(u2 == 'https://worldofwarcraft.blizzard.com/en-us/forever/eu/armory/character/%D0%BF%D0%BE%D0%BF%D0%B5%D0%BB%D1%8F%D1%81%D1%82%D0%B0-%D0%BA%D0%B0%D0%B7%D0%BA%D0%B0', u2)
    ''')


def test_worst_case_40_member_serialization():
    lua = make_env()
    lua.execute('''
        local S = OldKraken.GuildStatics
        local roster = {}
        for i = 1, 40 do
            roster[i] = { name = 'ПерсонажІм' .. string.format('%02d', i), classFile = 'DEATHKNIGHT', role = 'D' }
        end
        local s = {
            id = 'st1234567890',
            name = string.rep('А', 30), -- 60 bytes UTF-8
            rl = 'Лидер Рейду Довге Імя',
            size = 40,
            style = 'hardcore',
            loot = 'SR + MS>OS Loot Council',
            days = { 'Пн', 'Вт', 'Ср', 'Чт', 'Пт', 'Сб', 'Нд' },
            timeStart = '20:00',
            timeEnd = '23:30',
            open = true,
            needs = { T = 2, H = 6, D = 12 },
            desc = string.rep('Б', 90), -- 180 bytes UTF-8
            roster = roster,
            rev = 99,
            updatedAt = 1700000123,
        }
        local payload = S._encodeStatic(s)
        assert(payload ~= nil, '40-member static should encode')
        assert(#payload <= 2560, 'Payload exceeds 2560 B: ' .. tostring(#payload))
        local decoded = S._decodeStatic(payload)
        assert(decoded ~= nil and #decoded.roster == 40 and decoded.roster[40].classFile == 'DEATHKNIGHT')
    ''')


def test_whisper_fail_closed_and_self_app_local():
    lua = make_env(player_name='Noxter')
    lua.execute('''
        local S = OldKraken.GuildStatics
        local comm = OldKraken.Communication
        local sentProtos = {}
        local origSend = comm.SendProtocol
        comm.SendProtocol = function(self, kind, payload, target)
            sentProtos[#sentProtos + 1] = { kind = kind, payload = payload, target = target }
            return origSend(self, kind, payload, target)
        end

        -- 1. Self-application must NEVER call SendProtocol / queue addon messages
        local own, err = S:SaveStatic({
            name = 'Мій Статик', size = 20, style = 'progress', loot = 'MS > OS',
            days = { 'Ср', 'Нд' }, timeStart = '20:00', timeEnd = '23:00',
            open = true, needs = { T = 1, H = 2, D = 5 }, desc = 'Опис'
        })
        assert(own ~= nil, err)
        comm.queue = {}
        local ok, appId = S:SubmitApplication(own.id, {
            applicant = 'МійАльт', classFile = 'MAGE', level = 60, role = 'D', attendance = 'full', note = 'Твінк'
        })
        assert(ok == true and #comm.queue == 0, 'Self-app must be local-only')
        assert(S:GetPendingInboxCount(own.id) == 1)

        -- 2. STAPP / STRESP cannot be sent if WHISPER is unavailable (unknown version / offline)
        local okFail, reason = comm:SendProtocol('STAPP', 'payload', 'Невідомий')
        assert(okFail == false and reason == 'whisper unavailable', tostring(reason))

        -- 3. STAPP / STRESP over GUILD channel must be rejected on receive
        local called = false
        local origHandler = comm.handlers['STAPP']
        comm.handlers['STAPP'] = function() called = true end
        local hex = ('a'):gsub('.', function(c) return string.format('%02X', c:byte()) end)
        comm:OnAddonMessage('OLDKRKN', 'GF2^STAPP^1-1^1^1^' .. hex, 'GUILD', 'Гравець')
        assert(called == false, 'STAPP on GUILD must be rejected')
        comm.handlers['STAPP'] = origHandler

        -- 4. Offline RL leaves a locally queued application.
        local remote = S._decodeStatic(S._encodeStatic({
            id = 'stremote1', name = 'Чужий', rl = 'Офлайн', size = 10, style = 'casual',
            loot = 'MS > OS', days = { 'Пт' }, timeStart = '21:00', timeEnd = '23:00',
            open = true, needs = { T = 1, H = 1, D = 2 }, desc = '', roster = {}, rev = 1, updatedAt = 1700000000
        }))
        OldKraken.DB.statics.guilds['Forever\001Old Kraken'].items['stremote1'] = remote
        local okOff, errOff = S:SubmitApplication('stremote1', {
            applicant = 'Noxter', classFile = 'WARRIOR', level = 60, role = 'T', attendance = 'full', note = ''
        })
        assert(okOff == true and S:GetMyAppFor('stremote1','Noxter').delivery=='waiting', tostring(errOff))
    ''')


def test_sentby_applicant_and_whisper_dropped():
    rl_lua = make_env(player_name='Лидер')
    pl_lua = make_env(player_name='Гравець')

    # RL creates static and syncs to player
    rl_lua.execute('''
        local S = OldKraken.GuildStatics
        local s = S:SaveStatic({
            name = 'Рейд Понеділок', size = 10, style = 'progress', loot = 'MS > OS',
            days = { 'Пн' }, timeStart = '20:00', timeEnd = '23:00',
            open = true, needs = { T = 1, H = 0, D = 0 }, desc = 'Тест'
        })
        assert(s ~= nil)
        _G.TEST_STATIC_ID = s.id
        _G.TEST_STATIC_PAYLOAD = S._encodeStatic(s)
    ''')
    static_id = rl_lua.eval('_G.TEST_STATIC_ID')
    static_payload = rl_lua.eval('_G.TEST_STATIC_PAYLOAD')

    # Player receives static via STNEW and applies with alt 'МійАльт'
    pl_lua.globals()._IN_PAYLOAD = static_payload
    pl_lua.execute('''
        local comm = OldKraken.Communication
        comm.handlers['STNEW']('Лидер', '1-1', _IN_PAYLOAD)
        local S = OldKraken.GuildStatics
        local ok, appId = S:SubmitApplication(_G.TEST_STATIC_ID or S:ListStatics()[1].id, {
            applicant = 'МійАльт', classFile = 'PRIEST', level = 60, role = 'T', attendance = 'full', note = 'Готовий'
        })
        assert(ok == true, tostring(appId))
        local msgs = {}
        for _, job in ipairs(comm.queue) do
            assert(job.channel == 'WHISPER' and job.target == 'Лидер')
            msgs[#msgs + 1] = job.message
        end
        assert(#msgs >= 1)
        _G.APP_FRAMES = msgs
    ''')
    app_frames = list(pl_lua.eval('_G.APP_FRAMES').values())

    # RL receives STAPP frames over WHISPER and accepts it
    for frame in app_frames:
        rl_lua.globals()._FRAME = frame
        rl_lua.execute("OldKraken.Communication:OnAddonMessage('OLDKRKN', _FRAME, 'WHISPER', 'Гравець')")

    rl_lua.execute('''
        local comm = OldKraken.Communication
        comm.queue = {}
        local S = OldKraken.GuildStatics
        local inbox = S:GetInboxForStatic(_G.TEST_STATIC_ID)
        assert(#inbox == 1 and inbox[1].applicant == 'МійАльт' and inbox[1].sentBy == 'Гравець')
        local ok = S:DecideApplication(inbox[1].id, 'accepted')
        assert(ok == true)
        assert(#S:GetInboxForStatic(_G.TEST_STATIC_ID) == 0, 'Decided app must be removed from inbox')
        local s = S:GetStatic(_G.TEST_STATIC_ID)
        assert(#s.roster == 1 and s.roster[1].name == 'МійАльт' and s.needs.T == 0)
        -- STRESP queued to sentBy ('Гравець')
        local respFrames = {}
        for _, q in ipairs(comm.queue) do
            if q.job and q.job.kind == 'STRESP' then
                assert(q.channel == 'WHISPER' and q.target == 'Гравець')
                respFrames[#respFrames + 1] = q.message
            end
        end
        assert(#respFrames >= 1)
        _G.RESP_FRAMES = respFrames
    ''')
    resp_frames = list(rl_lua.eval('_G.RESP_FRAMES').values())

    # Player receives STRESP frames over WHISPER and sees status accepted
    for frame in resp_frames:
        pl_lua.globals()._FRAME = frame
        pl_lua.execute("OldKraken.Communication:OnAddonMessage('OLDKRKN', _FRAME, 'WHISPER', 'Лидер')")

    pl_lua.execute(f'''
        local app = OldKraken.GuildStatics:GetMyAppFor({static_id!r}, 'МійАльт')
        assert(app ~= nil and app.status == 'accepted')
    ''')

    # Test COMM_WHISPER_DROPPED clears pending app
    pl_lua.execute(f'''
        local S = OldKraken.GuildStatics
        local ok, appId = S:SubmitApplication({static_id!r}, {{
            applicant = 'ДругийАльт', classFile = 'MAGE', level = 60, role = 'D', attendance = 'full', note = ''
        }})
        assert(ok == true)
        assert(S:GetMyAppFor({static_id!r}, 'ДругийАльт') ~= nil)
        OldKraken:Fire('COMM_WHISPER_DROPPED', 'STAPP', 'Лидер', 'targetOffline', nil)
        assert(S:GetMyAppFor({static_id!r}, 'ДругийАльт').delivery == 'waiting', 'Dropped WHISPER must keep the application queued')
    ''')


def test_tombstone_and_owner_auth_and_announce():
    lua = make_env(player_name='Noxter')
    lua.execute('''
        local S = OldKraken.GuildStatics
        local comm = OldKraken.Communication
        local sentProtos = {}
        local origSend = comm.SendProtocol
        comm.SendProtocol = function(self, kind, payload, target)
            sentProtos[#sentProtos + 1] = { kind = kind, payload = payload, target = target }
            return origSend(self, kind, payload, target)
        end
        local s = S:SaveStatic({
            name = 'Онікс', size = 20, style = 'casual', loot = 'MS > OS',
            days = { 'Сб' }, timeStart = '19:00', timeEnd = '21:00',
            open = true, needs = { T = 1, H = 1, D = 3 }, desc = 'Чіл'
        })
        assert(s ~= nil and s.rev == 1)

        -- Announce & 10-min cooldown
        assert(S:AnnounceStatic(s.id) == true)
        assert(S:GetAnnounceCooldownRemaining(s.id) == 600)
        local okCd, errCd = S:AnnounceStatic(s.id)
        assert(okCd == false and errCd == 'cooldown')
        local chat = GetSentChat()
        assert(#chat == 1 and chat[1].ch == 'GUILD')
        local formatted = OldKraken.GroupFinderChat:FormatAnnouncement(chat[1].msg)
        assert(formatted ~= nil and formatted:find('|Holdkraken:static:' .. s.id .. '|h', 1, true) ~= nil, tostring(formatted))

        -- Advance 600s -> cooldown expired
        AdvanceTime(600)
        assert(S:GetAnnounceCooldownRemaining(s.id) == 0)

        -- Non-owner STDEL / STUPD rejected
        local stalePayload = S._encodeStatic(s)
        comm.handlers['STUPD']('Інший', '9-1', stalePayload)
        assert(S:GetStatic(s.id).rev == 1)

        -- Delete creates tombstone; stale STSYNC does not resurrect
        assert(S:DeleteStatic(s.id) == true)
        assert(S:GetStatic(s.id) == nil)
        comm.handlers['STSYNC']('Noxter', '9-2', stalePayload)
        assert(S:GetStatic(s.id) == nil, 'Tombstone must block stale STSYNC resurrection')
    ''')


def test_tombstone_sync_ttl_and_prune():
    rl_lua = make_env(player_name='Лидер')
    pl_lua = make_env(player_name='Гравець')

    # RL creates static and syncs it to player
    rl_lua.execute('''
        local S = OldKraken.GuildStatics
        local s = S:SaveStatic({
            name = 'Накс 20', size = 20, style = 'progress', loot = 'MS > OS',
            days = { 'Чт' }, timeStart = '20:00', timeEnd = '23:00',
            open = true, needs = { T = 1, H = 2, D = 5 }, desc = 'Синк тест'
        })
        assert(s ~= nil and s.rev == 1)
        _G.T_ID = s.id
        _G.T_PAYLOAD = S._encodeStatic(s)
    ''')
    static_id = rl_lua.eval('_G.T_ID')
    stale_payload = rl_lua.eval('_G.T_PAYLOAD')

    pl_lua.globals()._IN_PAYLOAD = stale_payload
    pl_lua.execute(f'''
        OldKraken.Communication.handlers['STNEW']('Лидер', '1-1', _IN_PAYLOAD)
        assert(OldKraken.GuildStatics:GetStatic({static_id!r}) ~= nil)
    ''')

    # RL deletes static (tombstone rev=2, deletedAt=1700000000)
    rl_lua.execute(f'''
        assert(OldKraken.GuildStatics:DeleteStatic({static_id!r}) == true)
        assert(OldKraken.GuildStatics:GetStatic({static_id!r}) == nil)
    ''')

    # Advance > 24h (86401s) and then to exact 7-day boundary (604800s):
    # STQ must still include STDEL for the tombstone
    rl_lua.execute('''
        AdvanceTime(86401)
        local comm = OldKraken.Communication
        comm.queue = {}
        comm.handlers['STQ']('Гравець', '2-1', '')
        local stdelFrames = {}
        for _, q in ipairs(comm.queue) do
            if q.job and q.job.kind == 'STDEL' then
                stdelFrames[#stdelFrames + 1] = q.message
            end
        end
        assert(#stdelFrames == 1, 'Tombstone older than 24h within 7d TTL must be sent on STQ')

        -- Exact 7-day TTL boundary (604800s total) is still valid
        AdvanceTime(604800 - 86401)
        comm.queue = {}
        comm.handlers['STQ']('Гравець', '2-2', '')
        local boundaryFrames = {}
        for _, q in ipairs(comm.queue) do
            if q.job and q.job.kind == 'STDEL' then
                boundaryFrames[#boundaryFrames + 1] = q.message
            end
        end
        assert(#boundaryFrames == 1, 'Tombstone at exact 7d TTL boundary must still be sent')
        _G.STDEL_FRAMES = boundaryFrames
    ''')
    stdel_frames = list(rl_lua.eval('_G.STDEL_FRAMES').values())

    # Offline player returns and receives STDEL; static is deleted and stale STSYNC cannot resurrect
    for frame in stdel_frames:
        pl_lua.globals()._FRAME = frame
        pl_lua.execute("OldKraken.Communication:OnAddonMessage('OLDKRKN', _FRAME, 'GUILD', 'Лидер')")

    pl_lua.globals()._STALE_PAYLOAD = stale_payload
    pl_lua.execute(f'''
        local S = OldKraken.GuildStatics
        assert(S:GetStatic({static_id!r}) == nil, 'STDEL must remove static on returning client')
        OldKraken.Communication.handlers['STSYNC']('Лидер', '3-1', _STALE_PAYLOAD)
        assert(S:GetStatic({static_id!r}) == nil, 'Stale STSYNC must not resurrect deleted static')
    ''')

    # Past 7-day TTL (604830s total, respecting 30s reply throttle):
    # STQ must NOT send STDEL and tombstone must be pruned
    rl_lua.execute(f'''
        AdvanceTime(30)
        local comm = OldKraken.Communication
        comm.queue = {{}}
        comm.handlers['STQ']('Гравець', '2-3', '')
        for _, q in ipairs(comm.queue) do
            assert(not (q.job and q.job.kind == 'STDEL'), 'Expired tombstone must not be sent')
        end
        local bucket = OldKraken.DB.statics.guilds['Forever\001Old Kraken']
        assert(bucket.tombstones[{static_id!r}] == nil, 'Expired tombstone must be pruned')
    ''')

    # INITIALIZED also prunes expired tombstones on player side
    pl_lua.execute(f'''
        AdvanceTime(604801)
        local bucket = OldKraken.DB.statics.guilds['Forever\001Old Kraken']
        assert(bucket.tombstones[{static_id!r}] ~= nil)
        OldKraken:Fire('INITIALIZED')
        assert(bucket.tombstones[{static_id!r}] == nil, 'INITIALIZED must prune expired tombstone')
    ''')


def test_remove_roster_member_clears_inbox_and_marks_removed():
    rl_lua = make_env('Лидер')
    pl_lua = make_env('Гравець')

    def deliver(src_lua, dst_lua, sender):
        src_lua.execute('''
            local msgs = {}
            for _, job in ipairs(OldKraken.Communication.queue) do
                msgs[#msgs + 1] = { job.message, job.channel or 'GUILD' }
            end
            OldKraken.Communication.queue = {}
            _G._DELIVER_MSGS = msgs
        ''')
        msgs = list(src_lua.eval('_G._DELIVER_MSGS').values())
        for pair in msgs:
            dst_lua.globals()._MSG = pair[1]
            dst_lua.globals()._CHAN = pair[2]
            dst_lua.globals()._SENDER = sender
            dst_lua.execute("OldKraken.Communication:OnAddonMessage('OLDKRKN', _MSG, _CHAN, _SENDER)")

    rl_lua.execute('''
        local S = OldKraken.GuildStatics
        local s, err = S:SaveStatic({
            name = 'Roster Removal Test',
            size = 20,
            style = 'progress',
            loot = 'MS > OS',
            days = { 'Ср' },
            timeStart = '20:00',
            timeEnd = '23:00',
            open = true,
            needs = { T = 1, H = 1, D = 5 },
        })
        assert(s ~= nil, err)
        _G._TEST_SID = s.id
    ''')
    static_id = rl_lua.eval('_G._TEST_SID')

    deliver(rl_lua, pl_lua, 'Лидер')

    pl_lua.execute(f'''
        local S = OldKraken.GuildStatics
        local ok, err = S:SubmitApplication({static_id!r}, {{
            applicant = 'Гравець',
            classFile = 'MAGE',
            level = 60,
            role = 'D',
            attendance = 'full',
            note = 'Ready',
        }})
        assert(ok, err)
    ''')
    deliver(pl_lua, rl_lua, 'Гравець')

    rl_lua.execute(f'''
        local S = OldKraken.GuildStatics
        local inbox = S:GetInboxForStatic({static_id!r})
        assert(#inbox == 1)
        local ok = S:DecideApplication(inbox[1].id, 'accepted')
        assert(ok)
        assert(S:IsInRoster({static_id!r}, 'Гравець'))
    ''')
    deliver(rl_lua, pl_lua, 'Лидер')

    pl_lua.execute(f'''
        local S = OldKraken.GuildStatics
        assert(S:GetMyAppFor({static_id!r}, 'Гравець').status == 'accepted')
    ''')

    # RL removes player from roster -> inbox cleared, STUPD marks player's myApp as 'removed'
    rl_lua.execute(f'''
        local S = OldKraken.GuildStatics
        local ok = S:RemoveRosterMember({static_id!r}, 'Гравець')
        assert(ok)
        assert(not S:IsInRoster({static_id!r}, 'Гравець'))
        assert(#S:GetInboxForStatic({static_id!r}) == 0, 'Accepted app must be removed from inbox on roster kick')
    ''')
    deliver(rl_lua, pl_lua, 'Лидер')

    pl_lua.execute(f'''
        local S = OldKraken.GuildStatics
        local myApp = S:GetMyAppFor({static_id!r}, 'Гравець')
        assert(myApp and myApp.status == 'removed', 'Player myApp must become removed on STUPD')
        local ok = S:SubmitApplication({static_id!r}, {{
            applicant = 'Гравець',
            classFile = 'MAGE',
            level = 60,
            role = 'D',
            attendance = 'full',
        }})
        assert(ok, 'Removed player must be able to re-apply')
    ''')

    # Self-application + self-removal by RL locally
    rl_lua.execute(f'''
        local S = OldKraken.GuildStatics
        local ok, appId = S:SubmitApplication({static_id!r}, {{
            applicant = 'Лидер',
            classFile = 'WARRIOR',
            level = 60,
            role = 'T',
            attendance = 'full',
        }})
        assert(ok)
        assert(S:DecideApplication(appId, 'accepted'))
        assert(S:RemoveRosterMember({static_id!r}, 'Лидер'))
        assert(#S:GetInboxForStatic({static_id!r}) == 0)
        assert(S:GetMyAppFor({static_id!r}, 'Лидер').status == 'removed')
    ''')


def test_full_roster_reserve_accept_preserves_needs_and_not_marked_removed():
    rl_lua = make_env('Лидер')
    pl_lua = make_env('Гравець')

    def deliver(src_lua, dst_lua, sender):
        src_lua.execute('''
            local msgs = {}
            for _, job in ipairs(OldKraken.Communication.queue) do
                msgs[#msgs + 1] = { job.message, job.channel or 'GUILD' }
            end
            OldKraken.Communication.queue = {}
            _G._DELIVER_MSGS = msgs
        ''')
        msgs = list(src_lua.eval('_G._DELIVER_MSGS').values())
        for pair in msgs:
            dst_lua.globals()._MSG = pair[1]
            dst_lua.globals()._CHAN = pair[2]
            dst_lua.globals()._SENDER = sender
            dst_lua.execute("OldKraken.Communication:OnAddonMessage('OLDKRKN', _MSG, _CHAN, _SENDER)")

    rl_lua.execute('''
        local S = OldKraken.GuildStatics
        local roster = {}
        for i = 1, 40 do
            roster[i] = { name = 'Member' .. i, classFile = 'WARRIOR', role = 'D' }
        end
        local s, err = S:SaveStatic({
            name = 'Full 40 Raid',
            size = 40,
            style = 'progress',
            loot = 'MS > OS',
            days = { 'Ср' },
            timeStart = '20:00',
            timeEnd = '23:00',
            open = true,
            needs = { T = 1, H = 1, D = 5 },
            roster = roster,
        })
        assert(s ~= nil, err)
        assert(#s.roster == 40)
        _G._TEST_SID = s.id
    ''')
    static_id = rl_lua.eval('_G._TEST_SID')
    deliver(rl_lua, pl_lua, 'Лидер')

    pl_lua.execute(f'''
        local S = OldKraken.GuildStatics
        local ok, err = S:SubmitApplication({static_id!r}, {{
            applicant = 'Резервіст',
            classFile = 'MAGE',
            level = 60,
            role = 'D',
            attendance = 'reserve',
            note = 'Bench ready',
        }})
        assert(ok, err)
    ''')
    deliver(pl_lua, rl_lua, 'Гравець')

    rl_lua.execute(f'''
        local S = OldKraken.GuildStatics
        local inbox = S:GetInboxForStatic({static_id!r})
        assert(#inbox == 1)
        local ok, err = S:DecideApplication(inbox[1].id, 'accepted')
        assert(ok, err)
        local s = S:GetStatic({static_id!r})
        assert(#s.roster == 41, 'Reserve applicant must be added past 40')
        assert(S:IsInRoster({static_id!r}, 'Резервіст'), 'Reserve applicant must be in roster')
        assert(S:IsReserveMember({static_id!r}, 'Резервіст'), 'Added applicant past 40 must be reserve')
        local mainCnt, resCnt, totCnt = S:GetRosterCounts(s)
        assert(mainCnt == 40 and resCnt == 1 and totCnt == 41)
        assert(s.needs.D == 5, 'Needs must not decrement when reserve applicant is added to roster')
    ''')
    deliver(rl_lua, pl_lua, 'Лидер')

    pl_lua.execute(f'''
        local S = OldKraken.GuildStatics
        local myApp = S:GetMyAppFor({static_id!r}, 'Резервіст')
        assert(myApp and myApp.status == 'accepted', 'Reserve accepted app must not be marked removed on STUPD')
    ''')

    # Subsequent STUPD/STSYNC while roster stays at 40 must keep reserve status as accepted
    rl_lua.execute(f'''
        local S = OldKraken.GuildStatics
        local s = S:GetStatic({static_id!r})
        local ok, err = S:SaveStatic({{
            id = s.id,
            name = s.name,
            size = s.size,
            style = s.style,
            loot = s.loot,
            days = s.days,
            timeStart = s.timeStart,
            timeEnd = s.timeEnd,
            open = s.open,
            needs = s.needs,
            desc = 'Updated desc',
        }})
        assert(ok, err)
    ''')
    deliver(rl_lua, pl_lua, 'Лидер')

    pl_lua.execute(f'''
        local S = OldKraken.GuildStatics
        local myApp = S:GetMyAppFor({static_id!r}, 'Резервіст')
        assert(myApp and myApp.status == 'accepted', 'Subsequent STUPD/STSYNC must keep reserve app accepted')
    ''')


def test_delete_static_clears_my_apps_and_dismiss_non_pending():
    rl_lua = make_env('Лидер')
    pl_lua = make_env('Гравець')

    def deliver(src_lua, dst_lua, sender):
        queue = list(src_lua.eval('OldKraken.Communication.queue'))
        pairs = []
        for idx in range(1, len(queue) + 1):
            job = src_lua.eval(f'OldKraken.Communication.queue[{idx}]')
            pairs.append((job['message'], job['channel'] or 'GUILD'))
        src_lua.execute('OldKraken.Communication.queue = {}')
        for msg, chan in pairs:
            dst_lua.globals()._MSG = msg
            dst_lua.globals()._CHAN = chan
            dst_lua.globals()._SENDER = sender
            dst_lua.execute("OldKraken.Communication:OnAddonMessage('OLDKRKN', _MSG, _CHAN, _SENDER)")

    rl_lua.execute('''
        local S = OldKraken.GuildStatics
        local s, err = S:SaveStatic({
            name = 'Delete Cleanup Test',
            size = 20,
            style = 'progress',
            loot = 'MS > OS',
            days = { 'Ср' },
            timeStart = '20:00',
            timeEnd = '23:00',
            open = true,
            needs = { T = 1, H = 1, D = 5 },
        })
        assert(s ~= nil, err)
        _G._DEL_SID = s.id
        local ok, appId = S:SubmitApplication(s.id, {
            applicant = 'Лидер',
            classFile = 'WARRIOR',
            level = 60,
            role = 'T',
            attendance = 'full',
        })
        assert(ok, appId)
        assert(S:DecideApplication(appId, 'accepted'))
    ''')
    static_id = rl_lua.eval('_G._DEL_SID')
    deliver(rl_lua, pl_lua, 'Лидер')

    pl_lua.execute(f'''
        local S = OldKraken.GuildStatics
        local ok, appId = S:SubmitApplication({static_id!r}, {{
            applicant = 'Гравець',
            classFile = 'MAGE',
            level = 60,
            role = 'D',
            attendance = 'full',
        }})
        assert(ok, appId)
    ''')
    deliver(pl_lua, rl_lua, 'Гравець')

    rl_lua.execute(f'''
        local S = OldKraken.GuildStatics
        assert(S:DeleteStatic({static_id!r}))
        assert(S:GetMyAppFor({static_id!r}, 'Лидер') == nil, 'DeleteStatic must clear owner myApps')
    ''')
    deliver(rl_lua, pl_lua, 'Лидер')

    pl_lua.execute(f'''
        local S = OldKraken.GuildStatics
        assert(S:GetMyAppFor({static_id!r}, 'Гравець') == nil, 'STDEL must clear player myApps')
    ''')


def make_invite_env(player_name='Лидер'):
    lua = make_env(player_name=player_name)
    lua.execute('''
        local frames = {}
        local origCreateFrame = CreateFrame
        function CreateFrame(...)
            local f = origCreateFrame(...)
            f.shown = false
            f.events = {}
            function f:RegisterEvent(ev) self.events[ev] = true end
            function f:Show() self.shown = true end
            function f:Hide() self.shown = false end
            frames[#frames + 1] = f
            return f
        end
        _G._GetCreatedFrames = function() return frames end
    ''')
    # Reload GuildStatics.lua so its hidden inviteFrame uses the instrumented CreateFrame
    lua.execute((ROOT / 'GuildStatics.lua').read_text(encoding='utf-8'))
    lua.execute('''
        _G._INVITES = {}
        _G._CONVERTS = 0
        _G._IN_RAID = false
        _G._GROUP_COUNT = 0
        _G._IS_LEADER = true
        _G._IS_ASSISTANT = false
        _G._IN_COMBAT = false
        _G._IN_PARTY_SET = {}
        _G._IN_RAID_SET = {}
        _G._CHAT_ERRORS = {}

        OldKraken.PrintError = function(_, msg)
            _G._CHAT_ERRORS[#_G._CHAT_ERRORS + 1] = msg
        end

        function UnitInRaid(name) return _G._IN_RAID_SET[name] and 1 or nil end
        function UnitInParty(name) return _G._IN_PARTY_SET[name] and true or nil end
        function IsInRaid() return _G._IN_RAID end
        function GetNumGroupMembers() return _G._GROUP_COUNT end
        function UnitIsGroupLeader() return _G._IS_LEADER end
        function UnitIsGroupAssistant() return _G._IS_ASSISTANT end
        function InCombatLockdown() return _G._IN_COMBAT end

        C_PartyInfo = {
            InviteUnit = function(name)
                _G._INVITES[#_G._INVITES + 1] = name
                return true
            end,
            ConvertToRaid = function()
                _G._CONVERTS = _G._CONVERTS + 1
                _G._IN_RAID = true
                return true
            end,
        }

        -- Populate guild roster with 7 online members + 1 offline + RL
        OldKraken.Roster.members = {
            { name = 'Лидер', online = true },
            { name = 'Гравець1', online = true },
            { name = 'Гравець2', online = true },
            { name = 'Гравець3', online = true },
            { name = 'Гравець4', online = true },
            { name = 'Гравець5', online = true },
            { name = 'Гравець6', online = true },
            { name = 'Угрупі', online = true },
            { name = 'Офлайн', online = false },
        }
        _G._IN_PARTY_SET['Угрупі'] = true

        local S = OldKraken.GuildStatics
        local s, err = S:SaveStatic({
            name = 'Мас Інвайт Статик',
            size = 20,
            style = 'progress',
            loot = 'MS > OS',
            days = { 'Ср' },
            timeStart = '20:00',
            timeEnd = '23:00',
            open = true,
            needs = { T = 1, H = 1, D = 5 },
            roster = {
                { name = 'Лидер', classFile = 'WARRIOR', role = 'T' },
                { name = 'Офлайн', classFile = 'MAGE', role = 'D' },
                { name = 'Угрупі', classFile = 'PRIEST', role = 'H' },
                { name = 'Гравець1', classFile = 'ROGUE', role = 'D' },
                { name = 'Гравець2', classFile = 'HUNTER', role = 'D' },
                { name = 'Гравець3', classFile = 'DRUID', role = 'H' },
                { name = 'Гравець4', classFile = 'WARLOCK', role = 'D' },
                { name = 'Гравець5', classFile = 'SHAMAN', role = 'H' },
                { name = 'Гравець6', classFile = 'PALADIN', role = 'T' },
            },
        })
        assert(s ~= nil, err)
        _G._SID = s.id
    ''')
    return lua


def test_mass_invite_rl_guard_and_filtering():
    lua = make_invite_env('Лидер')
    lua.execute('''
        local S = OldKraken.GuildStatics
        assert(S:HasInvitableMembers(_G._SID) == true)
        local list = S:GetInvitableMembers(_G._SID)
        assert(#list == 6, 'Expected 6 eligible members, got ' .. #list)
        assert(list[1] == 'Гравець1' and list[6] == 'Гравець6')

        -- Non-RL cannot invite even if static is present locally
        function UnitName() return 'Гравець1', nil end
        assert(S:HasInvitableMembers(_G._SID) == false)
        assert(#S:GetInvitableMembers(_G._SID) == 0)
        assert(S:InviteAll(_G._SID) == false)
    ''')


def test_mass_invite_solo_cap_conversion_and_raid_continuation():
    lua = make_invite_env('Лидер')
    lua.execute('''
        local S = OldKraken.GuildStatics
        local frames = _G._GetCreatedFrames()
        local pumpFrame = frames[#frames]
        assert(pumpFrame.events['GROUP_ROSTER_UPDATE'] == true)
        assert(pumpFrame.shown == false)

        -- Start InviteAll while solo: sends 1st invite immediately, shows pump frame
        assert(S:InviteAll(_G._SID) == true)
        assert(#_G._INVITES == 1 and _G._INVITES[1] == 'Гравець1')
        assert(pumpFrame.shown == true)

        -- Pump 3 more solo invites (0.8s each) up to solo cap 4
        for i = 2, 4 do
            pumpFrame.scripts.OnUpdate(pumpFrame, 0.8)
            assert(#_G._INVITES == i, 'Expected ' .. i .. ' solo invites')
        end

        -- 5th solo tick must NOT invite because sentSolo == 4 and not in raid yet
        pumpFrame.scripts.OnUpdate(pumpFrame, 0.8)
        assert(#_G._INVITES == 4, 'Solo cap 4 must hold before party->raid conversion')

        -- Гравець1 accepts -> group count becomes 2, GROUP_ROSTER_UPDATE fires
        _G._GROUP_COUNT = 2
        _G._IN_PARTY_SET['Гравець1'] = true
        pumpFrame.scripts.OnEvent(pumpFrame, 'GROUP_ROSTER_UPDATE')
        assert(_G._CONVERTS == 1, 'Must convert party to raid')
        assert(_G._IN_RAID == true)
        assert(#_G._INVITES == 4, 'Convert tick returns before next invite')

        -- Now in raid: remaining 2 members (Гравець5, Гравець6) are invited on 0.8s ticks
        pumpFrame.scripts.OnUpdate(pumpFrame, 0.8)
        assert(#_G._INVITES == 5 and _G._INVITES[5] == 'Гравець5')
        pumpFrame.scripts.OnUpdate(pumpFrame, 0.8)
        assert(#_G._INVITES == 6 and _G._INVITES[6] == 'Гравець6')

        -- Next tick sees queue exhausted while inRaid -> clears job and hides frame
        pumpFrame.scripts.OnUpdate(pumpFrame, 0.8)
        assert(pumpFrame.shown == false)
    ''')


def test_mass_invite_convert_cooldown_combat_and_permissions():
    lua = make_invite_env('Лидер')
    lua.execute('''
        local S = OldKraken.GuildStatics
        local frames = _G._GetCreatedFrames()
        local pumpFrame = frames[#frames]

        -- Simulate ConvertToRaid not immediately flipping IsInRaid; test 5s retry cooldown
        C_PartyInfo.ConvertToRaid = function()
            _G._CONVERTS = _G._CONVERTS + 1
            return true
        end
        _G._GROUP_COUNT = 2
        assert(S:InviteAll(_G._SID) == true)
        assert(_G._CONVERTS == 1)
        pumpFrame.scripts.OnUpdate(pumpFrame, 0.8)
        assert(_G._CONVERTS == 1, '5s convert retry cooldown must prevent spam')
        AdvanceTime(5)
        -- Flip IsInRaid on this retry
        C_PartyInfo.ConvertToRaid = function()
            _G._CONVERTS = _G._CONVERTS + 1
            _G._IN_RAID = true
            return true
        end
        pumpFrame.scripts.OnUpdate(pumpFrame, 0.8)
        assert(_G._CONVERTS == 2)

        -- Combat pause & resume
        _G._IN_COMBAT = true
        pumpFrame.scripts.OnUpdate(pumpFrame, 0.8)
        assert(#_G._INVITES == 0, 'Must pause during combat')
        assert(pumpFrame.shown == true, 'Frame stays active during combat pause')
        _G._IN_COMBAT = false
        pumpFrame.scripts.OnUpdate(pumpFrame, 0.8)
        assert(#_G._INVITES == 1 and _G._INVITES[1] == 'Гравець1', 'Must resume after combat')

        -- Assistant is allowed
        _G._IS_LEADER = false
        _G._IS_ASSISTANT = true
        pumpFrame.scripts.OnUpdate(pumpFrame, 0.8)
        assert(#_G._INVITES == 2 and _G._INVITES[2] == 'Гравець2', 'Assistant must be allowed')

        -- Losing both leader and assistant stops queue with error
        _G._IS_ASSISTANT = false
        pumpFrame.scripts.OnUpdate(pumpFrame, 0.8)
        assert(#_G._INVITES == 2)
        assert(#_G._CHAT_ERRORS == 1)
        assert(pumpFrame.shown == false)
    ''')


def test_mass_invite_raid_cap_40_and_expiry():
    lua = make_invite_env('Лидер')
    lua.execute('''
        local S = OldKraken.GuildStatics
        local frames = _G._GetCreatedFrames()
        local pumpFrame = frames[#frames]

        _G._IN_RAID = true
        _G._GROUP_COUNT = 40
        assert(S:InviteAll(_G._SID) == true)
        assert(#_G._INVITES == 0, 'Raid cap 40 must stop invites')
        assert(pumpFrame.shown == false)

        -- Expiry after 300s
        _G._IN_RAID = false
        _G._GROUP_COUNT = 0
        assert(S:InviteAll(_G._SID) == true)
        assert(#_G._INVITES == 1)
        AdvanceTime(301)
        pumpFrame.scripts.OnUpdate(pumpFrame, 0.8)
        assert(#_G._INVITES == 1, 'Expired job must not invite')
        assert(pumpFrame.shown == false)
    ''')


def test_mass_invite_small_queue_finishes_without_raid_convert():
    lua = make_invite_env('Лидер')
    lua.execute('''
        local S = OldKraken.GuildStatics
        local frames = _G._GetCreatedFrames()
        local pumpFrame = frames[#frames]

        -- 1-candidate queue: finishes immediately after sending the single invite
        local s1, err1 = S:SaveStatic({
            name = 'Solo 1 Candidate',
            size = 10,
            style = 'progress',
            loot = 'MS > OS',
            days = { 'Пт' },
            timeStart = '20:00',
            timeEnd = '22:00',
            open = true,
            needs = { T = 0, H = 0, D = 1 },
            roster = {
                { name = 'Лидер', classFile = 'WARRIOR', role = 'T' },
                { name = 'Гравець1', classFile = 'ROGUE', role = 'D' },
            },
        })
        assert(s1 ~= nil, err1)
        assert(S:InviteAll(s1.id) == true)
        assert(#_G._INVITES == 1 and _G._INVITES[1] == 'Гравець1')
        assert(pumpFrame.shown == false, '1-candidate queue must finish immediately')
        assert(_G._CONVERTS == 0)

        -- Even if Гравець1 accepts and GROUP_ROSTER_UPDATE fires, no raid conversion happens
        _G._GROUP_COUNT = 2
        _G._IN_PARTY_SET['Гравець1'] = true
        pumpFrame.scripts.OnEvent(pumpFrame, 'GROUP_ROSTER_UPDATE')
        assert(_G._CONVERTS == 0, 'Must not convert to raid when queue is exhausted')

        -- Reset state for 4-candidate queue
        _G._INVITES = {}
        _G._CONVERTS = 0
        _G._GROUP_COUNT = 0
        _G._IN_PARTY_SET['Гравець1'] = nil

        local s4, err4 = S:SaveStatic({
            name = 'Small 4 Candidates',
            size = 10,
            style = 'progress',
            loot = 'MS > OS',
            days = { 'Сб' },
            timeStart = '20:00',
            timeEnd = '22:00',
            open = true,
            needs = { T = 0, H = 1, D = 3 },
            roster = {
                { name = 'Лидер', classFile = 'WARRIOR', role = 'T' },
                { name = 'Гравець1', classFile = 'ROGUE', role = 'D' },
                { name = 'Гравець2', classFile = 'HUNTER', role = 'D' },
                { name = 'Гравець3', classFile = 'DRUID', role = 'H' },
                { name = 'Гравець4', classFile = 'WARLOCK', role = 'D' },
            },
        })
        assert(s4 ~= nil, err4)
        assert(S:InviteAll(s4.id) == true)
        assert(#_G._INVITES == 1)
        assert(pumpFrame.shown == true)

        for i = 2, 4 do
            pumpFrame.scripts.OnUpdate(pumpFrame, 0.8)
            assert(#_G._INVITES == i)
        end
        assert(pumpFrame.shown == false, '4-candidate queue must finish and hide frame after 4th invite')
        assert(_G._CONVERTS == 0, 'Must not convert to raid when nobody accepted')

        -- Late acceptance must not trigger unnecessary raid conversion
        _G._GROUP_COUNT = 2
        _G._IN_PARTY_SET['Гравець1'] = true
        pumpFrame.scripts.OnEvent(pumpFrame, 'GROUP_ROSTER_UPDATE')
        assert(_G._CONVERTS == 0, 'Late acceptance after exhausted 4-candidate queue must not convert to raid')

        -- 5-candidate queue where 5th goes offline while waiting at solo cap 4 -> cleans up without convert
        _G._INVITES = {}
        _G._CONVERTS = 0
        _G._GROUP_COUNT = 0
        _G._IN_PARTY_SET['Гравець1'] = nil

        local s5, err5 = S:SaveStatic({
            name = 'Drop 5th Candidate',
            size = 10,
            style = 'progress',
            loot = 'MS > OS',
            days = { 'Нд' },
            timeStart = '20:00',
            timeEnd = '22:00',
            open = true,
            needs = { T = 0, H = 1, D = 4 },
            roster = {
                { name = 'Лидер', classFile = 'WARRIOR', role = 'T' },
                { name = 'Гравець1', classFile = 'ROGUE', role = 'D' },
                { name = 'Гравець2', classFile = 'HUNTER', role = 'D' },
                { name = 'Гравець3', classFile = 'DRUID', role = 'H' },
                { name = 'Гравець4', classFile = 'WARLOCK', role = 'D' },
                { name = 'Гравець5', classFile = 'SHAMAN', role = 'H' },
            },
        })
        assert(s5 ~= nil, err5)
        assert(S:InviteAll(s5.id) == true)
        for i = 2, 4 do
            pumpFrame.scripts.OnUpdate(pumpFrame, 0.8)
        end
        assert(#_G._INVITES == 4)
        assert(pumpFrame.shown == true, 'Must keep waiting when 5th candidate is still eligible')

        -- 5th candidate goes offline, then 1st accepts -> must finish without ConvertToRaid
        OldKraken.Roster.members[6].online = false
        _G._GROUP_COUNT = 2
        _G._IN_PARTY_SET['Гравець1'] = true
        pumpFrame.scripts.OnEvent(pumpFrame, 'GROUP_ROSTER_UPDATE')
        assert(pumpFrame.shown == false, 'Must finish when remaining candidate becomes ineligible')
        assert(_G._CONVERTS == 0, 'Must not convert to raid when no eligible candidates remain')
    ''')


def test_mass_invite_single_failure_continues_and_caches_roster():
    lua = make_invite_env('Лидер')
    lua.execute('''
        local S = OldKraken.GuildStatics
        local frames = _G._GetCreatedFrames()
        local pumpFrame = frames[#frames]

        -- Single GetGuildRosterInfo scan per PumpInvites pass (not O(N*G))
        local rosterCalls = 0
        local guild = {
            { 'Лидер-Forever', true },
            { 'Гравець1-Forever', true },
            { 'Гравець2-Forever', true },
            { 'Гравець3-Forever', true },
            { 'Гравець4-Forever', true },
            { 'Гравець5-Forever', true },
            { 'Гравець6-Forever', true },
        }
        _G.GetNumGuildMembers = function() return #guild end
        _G.GetGuildRosterInfo = function(i)
            rosterCalls = rosterCalls + 1
            local row = guild[i]
            if not row then return nil end
            return row[1], nil, nil, nil, nil, nil, nil, nil, row[2]
        end

        _G._IN_RAID = true
        _G._GROUP_COUNT = 2
        local origInvite = C_PartyInfo.InviteUnit
        C_PartyInfo.InviteUnit = function(name)
            if name == 'Гравець2' then return false end
            if name == 'Гравець4' then error('transient error') end
            return origInvite(name)
        end

        rosterCalls = 0
        assert(S:InviteAll(_G._SID) == true)
        -- InviteAll scans once (#guild) + PumpInvites scans once (#guild)
        assert(rosterCalls == #guild * 2, 'Expected 1 guild scan per pass, got ' .. tostring(rosterCalls))

        for i = 1, 8 do
            pumpFrame.scripts.OnUpdate(pumpFrame, 0.8)
        end
        assert(#_G._INVITES == 4, 'Remaining 4 players must still be invited despite 2 failures, got ' .. #_G._INVITES)
        assert(#_G._CHAT_ERRORS == 1, 'Error must be warned once per job, got ' .. #_G._CHAT_ERRORS)
        assert(pumpFrame.shown == false, 'Frame must hide once queue is exhausted')

        -- Verify realm ambiguity semantics through the cached buildOnlineLookup() path in InviteAll
        guild[#guild + 1] = { 'Гравець1-OtherRealm', true }
        _G._INVITES = {}
        assert(S:InviteAll(_G._SID) == true)
        for i = 1, 8 do
            pumpFrame.scripts.OnUpdate(pumpFrame, 0.8)
        end
        for _, invited in ipairs(_G._INVITES) do
            assert(invited ~= 'Гравець1', 'Ambiguous Гравець1 must be skipped by cached buildOnlineLookup()')
        end
        assert(S:IsPlayerOnline('Гравець1') == false)
        assert(S:IsPlayerOnline('Гравець1-Forever') == true)
    ''')


def test_free_agents_relay_and_tombstone_protection():
    lua = make_env(player_name='Noxter')
    lua.execute('''
        local S = OldKraken.GuildStatics
        local C = OldKraken.Communication
        local G = OldKraken.GroupFinder
        local now = GetServerTime()

        -- 1. Publish own profile directly
        local ownFa, err = S:PublishFreeAgent({
            roles = { 'T', 'D' },
            days = { 'Сб', 'Нд' },
            timeStart = '19:00',
            timeEnd = '23:00',
            style = 'progress',
            note = 'Own note',
        })
        assert(ownFa ~= nil, err)
        assert(ownFa.rev == 1)

        -- Relay with higher rev must NOT overwrite own/direct profile
        local forgedRelayPayload = G._pack({
            'Noxter', 'Noxter', 'WR', '60', '001', '1000000', '20:00', '22:00', 'casual', 'Hijacked', '99', tostring(now + 10), '1'
        })
        S._applyIncomingFreeAgent('Релейщик', forgedRelayPayload, true)
        local curOwn = S:GetMyFreeAgents()[1]
        assert(curOwn ~= nil and curOwn.note == 'Own note' and curOwn.rev == 1 and not curOwn.relayed, 'Relay must not overwrite own profile')

        -- Self-relay (sender == owner) must be rejected
        local selfRelayPayload = G._pack({
            'Інший', 'Інший', 'MG', '60', '001', '1000000', '19:00', '22:00', 'progress', 'SelfRelay', '1', tostring(now), '1'
        })
        S._applyIncomingFreeAgent('Інший', selfRelayPayload, true)
        local db = OldKraken.DB.statics.guilds['Forever\001Old Kraken']
        assert(db.freeAgents['Інший'] == nil, 'Self-relay must be rejected')

        -- Own profile can be restored from a third-party relay when local data is missing.
        db.freeAgents['Noxter'] = nil
        local ownRelayPayload = G._pack({
            'Noxter', 'Noxter', 'WR', '60', '101', '1000000', '19:00', '23:00', 'progress', 'RestoredOwn', '2', tostring(now + 20), '1'
        })
        S._applyIncomingFreeAgent('Релейщик', ownRelayPayload, true)
        assert(db.freeAgents['Noxter'] ~= nil and not db.freeAgents['Noxter'].relayed,
            'Relayed own profile must be restored as authoritative')
        assert(#S:GetMyFreeAgents() == 1 and S:GetMyFreeAgents()[1].note == 'RestoredOwn',
            'Restored own profile must appear in My Profiles')

        -- A cached own relay already in SavedVariables must be promoted even when
        -- the incoming relay is older; keep the newer local copy's content.
        db.freeAgents['Noxter'] = {
            name = 'Noxter', owner = 'Noxter', classFile = 'WR', level = 60,
            roles = { 'T' }, days = { 'Пн' }, timeStart = '19:00', timeEnd = '23:00',
            style = 'progress', note = 'NewerCachedCopy', rev = 4,
            updatedAt = now + 40, relayed = true,
        }
        S._applyIncomingFreeAgent('Релейщик', ownRelayPayload, true)
        assert(db.freeAgents['Noxter'].note == 'NewerCachedCopy'
            and not db.freeAgents['Noxter'].relayed,
            'Existing newer own relay must be promoted without replacing its data')

        -- A confirmed alt can restore the main character's profile as authoritative.
        db.freeAgents['Noxter'] = nil
        UnitName = function() return 'AltNoxter', nil end
        OldKraken.GuildRosterAlts = {
            GetMemberGroup = function(_, name)
                if name == 'Noxter' or name == 'AltNoxter' then
                    return { main = 'Noxter', members = { 'Noxter', 'AltNoxter' } }
                end
                return nil
            end
        }
        local altRelayPayload = G._pack({
            'Noxter', 'Noxter', 'WR', '60', '001', '1000000', '19:00', '23:00', 'progress', 'AltRestored', '5', tostring(now + 50), '1'
        })
        S._applyIncomingFreeAgent('Релейщик', altRelayPayload, true)
        assert(db.freeAgents['Noxter'].note == 'AltRestored'
            and not db.freeAgents['Noxter'].relayed,
            'Confirmed alt must restore the main character profile as authoritative')
        UnitName = function() return 'Noxter', nil end
        OldKraken.GuildRosterAlts = nil

        -- Direct record from Гравець, then relay with higher rev must NOT overwrite direct record
        local directPayload = G._pack({
            'Гравець', 'Гравець', 'PR', '60', '010', '0000011', '19:00', '23:00', 'progress', 'Direct', '2', tostring(now), '1'
        })
        S._applyIncomingFreeAgent('Гравець', directPayload, false)
        assert(db.freeAgents['Гравець'] ~= nil and not db.freeAgents['Гравець'].relayed)

        local relayHigherPayload = G._pack({
            'Гравець', 'Гравець', 'PR', '60', '001', '0000011', '19:00', '23:00', 'casual', 'StaleRelay', '10', tostring(now + 5), '1'
        })
        S._applyIncomingFreeAgent('Релейщик', relayHigherPayload, true)
        assert(db.freeAgents['Гравець'].note == 'Direct' and not db.freeAgents['Гравець'].relayed, 'Relay must not overwrite direct record')

        -- Accepted relay from third party is marked relayed = true
        local validRelayPayload = G._pack({
            'Вася', 'Вася', 'HT', '60', '001', '0000011', '19:00', '23:00', 'progress', 'Relayed', '1', tostring(now), '1'
        })
        S._applyIncomingFreeAgent('Релейщик', validRelayPayload, true)
        assert(db.freeAgents['Вася'] ~= nil and db.freeAgents['Вася'].relayed == true, 'Relay copy must be marked relayed=true')

        -- Direct STFA from Вася overwrites relayed copy even if rev is lower
        local directLowerPayload = G._pack({
            'Вася', 'Вася', 'HT', '60', '001', '0000011', '19:00', '23:00', 'progress', 'DirectWins', '1', tostring(now), '1'
        })
        S._applyIncomingFreeAgent('Вася', directLowerPayload, false)
        assert(db.freeAgents['Вася'].note == 'DirectWins' and not db.freeAgents['Вася'].relayed)

        -- 2. Remove own profile -> tombstone with owner; relay with higher rev must NOT resurrect it
        assert(S:RemoveFreeAgent('Noxter') == true)
        assert(db.freeAgents['Noxter'] == nil)
        assert(db.freeAgentTombstones['Noxter'] ~= nil and db.freeAgentTombstones['Noxter'].owner == 'Noxter')

        local resurrectRelay = G._pack({
            'Noxter', 'Noxter', 'WR', '60', '100', '0000011', '19:00', '23:00', 'progress', 'Zombie', '50', tostring(now + 100), '1'
        })
        S._applyIncomingFreeAgent('Релейщик', resurrectRelay, true)
        assert(db.freeAgents['Noxter'] == nil, 'Relay must not resurrect tombstoned profile')

        -- 3. STQ syncs own tombstones, but legacy tombstones without owner are kept fail-safe without inventing owner
        db.freeAgentTombstones['LegacyChar'] = { rev = 3, deletedAt = now }
        ClearSentAddon()
        S._syncMyFreeAgents(now)
        -- Flush queue (assemble multipart STFA frames)
        local byId = {}
        local sentTypes = {}
        while #C.queue > 0 do
            local job = table.remove(C.queue, 1)
            local _, kind, id, part, count, hex = strsplit('^', job.message)
            if kind == 'STFA' then
                local raw = hex:gsub('..', function(h) return string.char(tonumber(h, 16)) end)
                byId[id] = byId[id] or {}
                byId[id][tonumber(part)] = raw
                if tonumber(part) == tonumber(count) then
                    local full = table.concat(byId[id])
                    local f = G._unpackFields(full, 13)
                    if f then sentTypes[f[1]] = f[13] end
                end
            end
        end
        assert(sentTypes['Noxter'] == '0', 'Own tombstone must be synced on STQ')
        assert(sentTypes['LegacyChar'] == nil, 'Legacy tombstone without owner must not be re-sent')
        assert(db.freeAgentTombstones['LegacyChar'].owner == nil, 'Legacy tombstone must not invent owner')
    ''')


def test_free_agents_alt_ownership_and_publish_guard():
    lua = make_env(player_name='MainChar')
    lua.execute('''
        local S = OldKraken.GuildStatics

        -- Reject publishing on behalf of arbitrary external character when GuildRosterAlts is absent
        local faBad, errBad = S:PublishFreeAgent({
            name = 'Stranger',
            roles = { 'D' },
            days = { 'Сб' },
        })
        assert(faBad == nil and errBad == 'forbidden', 'PublishFreeAgent must reject external opts.name')

        -- Provide GuildRosterAlts with confirmed group { MainChar, AltChar }
        local currentPlayer = 'MainChar'
        UnitName = function() return currentPlayer, nil end
        OldKraken.GuildRosterAlts = {
            GetMemberGroup = function(_, name)
                if name == 'MainChar' or name == 'AltChar' then
                    return { main = 'MainChar', members = { 'MainChar', 'AltChar' } }
                end
                return nil
            end
        }

        local faMain, errMain = S:PublishFreeAgent({
            name = 'MainChar',
            roles = { 'T' },
            days = { 'Пн' },
            note = 'MainNote',
        })
        assert(faMain ~= nil, errMain)

        -- Switch character to AltChar -> can see, edit, and remove MainChar's profile
        currentPlayer = 'AltChar'
        local mine = S:GetMyFreeAgents()
        assert(#mine == 1 and mine[1].name == 'MainChar', 'Confirmed alt must see main Free Agent profile')

        local faEdited, errEdit = S:PublishFreeAgent({
            name = 'MainChar',
            roles = { 'T', 'D' },
            days = { 'Пн', 'Ср' },
            note = 'EditedByAlt',
        })
        assert(faEdited ~= nil and faEdited.note == 'EditedByAlt', errEdit)

        -- Unknown alt group remains fail-closed
        currentPlayer = 'OtherPlayer'
        assert(#S:GetMyFreeAgents() == 0, 'Unknown player must not see MainChar profile')
        assert(S:RemoveFreeAgent('MainChar') == false, 'Unknown player must not remove MainChar profile')

        -- Switch back to AltChar and remove
        currentPlayer = 'AltChar'
        assert(S:RemoveFreeAgent('MainChar') == true, 'Confirmed alt must be able to remove MainChar profile')
        local db = OldKraken.DB.statics.guilds['Forever\001Old Kraken']
        assert(db.freeAgentTombstones['MainChar'] ~= nil and db.freeAgentTombstones['MainChar'].owner ~= nil)
    ''')


def test_free_agents_invite_security_idempotency_drop_and_throttle():
    lua = make_env(player_name='Гравець')
    lua.execute('''
        local S = OldKraken.GuildStatics
        local C = OldKraken.Communication
        local G = OldKraken.GroupFinder
        local db = OldKraken.DB.statics.guilds['Forever\001Old Kraken']

        -- Publish own profile
        C.rosterPresence['RealRL-Forever'] = true
        C.rosterVersions['RealRL-Forever'] = '0.5.13-alpha.1'
        local fa = S:PublishFreeAgent({ roles = { 'D' }, days = { 'Сб' }, note = 'Looking' })
        assert(fa ~= nil)

        -- Store authoritative local static where RL is RealRL
        local staticPayload = G._pack({
            'st_1', 'RealStatic', 'RealRL', '20', 'progress', 'MS > OS', '0000011', '19:00', '23:00', '1',
            '0', '0', '1', 'Desc', '1', tostring(GetServerTime()), '0'
        })
        S._applyIncomingFreeAgent('Гравець', G._pack({
            'Гравець', 'Гравець', 'WR', '60', '001', '0000011', '19:00', '23:00', 'progress', 'Looking', '1', tostring(GetServerTime()), '1'
        }), false)
        -- Apply static via STNEW handler
        C.handlers.STNEW('RealRL', 'GUILD', staticPayload)
        assert(db.items['st_1'] ~= nil and db.items['st_1'].rl == 'RealRL')

        -- 1. Forged RL invite (sender != local static rl) must be rejected
        local forgedInv = G._pack({ 'inv_forged', 'st_1', 'RealStatic', 'FakeRL', 'Гравець', 'D', '0', '' })
        S._applyIncomingFaInvite('FakeRL', forgedInv)
        assert(db.myFaInvites['inv_forged'] == nil, 'Forged RL invite must be rejected when local static RL differs')

        -- 2. Wrong targetName (not current player or confirmed alt) must be rejected
        local wrongTargetInv = G._pack({ 'inv_other', 'st_1', 'RealStatic', 'RealRL', 'SomeoneElse', 'D', '0', '' })
        S._applyIncomingFaInvite('RealRL', wrongTargetInv)
        assert(db.myFaInvites['inv_other'] == nil, 'Invite for another player must be rejected')

        -- 3. Valid invite arrives
        local chatCount = 0
        OldKraken.Print = function() chatCount = chatCount + 1 end
        local validInv = G._pack({ 'inv_1', 'st_1', 'RealStatic', 'RealRL', 'Гравець', 'D', '0', 'Welcome' })
        S._applyIncomingFaInvite('RealRL', validInv)
        assert(db.myFaInvites['inv_1'] ~= nil and db.myFaInvites['inv_1'].status == 'pending')
        assert(chatCount == 1)

        -- 4. Accept invite -> STFAINVR queued, profile NOT deleted yet!
        assert(S:RespondFreeAgentInvite('inv_1', true) == true)
        assert(db.myFaInvites['inv_1'].status == 'accepted')
        assert(db.freeAgents['Гравець'] ~= nil, 'Profile must NOT be deleted on queue admission alone')

        -- Duplicate STFAINV with same id must NOT reset accepted status or spam chat
        S._applyIncomingFaInvite('RealRL', validInv)
        assert(db.myFaInvites['inv_1'].status == 'accepted', 'Duplicate STFAINV must not reset terminal/accepted status')
        assert(chatCount == 1, 'Duplicate STFAINV must not spam notification')

        -- 5. STFAINVR dropped -> reverts to pending (retryable) and keeps profile
        local dropId = db.myFaInvites['inv_1'].commId
        assert(dropId ~= nil)
        OldKraken:Fire('COMM_WHISPER_DROPPED', 'STFAINVR', 'RealRL', 'targetOffline', dropId)
        assert(db.myFaInvites['inv_1'].status == 'pending', 'Dropped STFAINVR must revert status to pending for retry')
        assert(db.freeAgents['Гравець'] ~= nil, 'Profile must remain intact after STFAINVR drop')

        -- Retry accept -> succeeds, then RL sends STUPD confirming Гравець is in roster -> profile is safely removed
        assert(S:RespondFreeAgentInvite('inv_1', true) == true)
        assert(db.myFaInvites['inv_1'].status == 'accepted')
        local updatedStatic = G._pack({
            'st_1', 'RealStatic', 'RealRL', '20', 'progress', 'MS > OS', '0000011', '19:00', '23:00', '1',
            '0', '0', '0', 'Desc', '2', tostring(GetServerTime() + 1), '1',
            'Гравець', 'WR', 'D', '0'
        })
        C.handlers.STUPD('RealRL', 'GUILD', updatedStatic)
        assert(db.freeAgents['Гравець'] == nil, 'Profile must be removed once RL STUPD confirms membership in roster')
    ''')


def test_free_agents_invite_30s_throttle_first_send_and_drop():
    lua = make_env(player_name='Лидер')
    lua.execute('''
        local S = OldKraken.GuildStatics
        local C = OldKraken.Communication
        local G = OldKraken.GroupFinder
        local s = S:SaveStatic({
            name = 'Throttle Static',
            size = 20,
            style = 'progress',
            loot = 'MS > OS',
            days = { 'Сб' },
            timeStart = '19:00',
            timeEnd = '23:00',
            open = true,
            needs = { T = 0, H = 0, D = 1 },
            roster = {},
        })
        assert(s ~= nil)

        -- Add online Free Agent Гравець
        S._applyIncomingFreeAgent('Гравець', G._pack({
            'Гравець', 'Гравець', 'WR', '60', '001', '0000011', '19:00', '23:00', 'progress', '', '1', tostring(GetServerTime()), '1'
        }), false)

        local ok, status = S:InviteFreeAgent('Гравець', s.id, { role = 'D' })
        assert(ok == true and status == 'pending')
        local inv = S:GetSentFreeAgentInvite(s.id, 'Гравець')
        assert(inv ~= nil and inv.commId ~= nil)

        -- Drop happens 5s later -> status becomes waiting and 30s throttle is enforced
        AdvanceTime(5)
        OldKraken:Fire('COMM_WHISPER_DROPPED', 'STFAINV', 'Гравець', 'targetOffline', inv.commId)
        assert(inv.status == 'waiting')
        assert(S:SendPendingFaInvites() == 0, 'Must throttle STFAINV for 30s after drop')

        AdvanceTime(29)
        assert(S:SendPendingFaInvites() == 0, 'Must still throttle at +29s')

        AdvanceTime(1)
        assert(S:SendPendingFaInvites() == 1, 'Must retry STFAINV at +30s')
        assert(inv.status == 'pending')
    ''')


def test_free_agents_english_localization():
    lua = make_env()
    lua.execute('''
        OldKraken.DB.settings.language = 'enUS'
        OldKraken.InitializeLocale(OldKraken.DB)
        local T = OldKraken.Translate
        -- Check key Free Agents & Statics strings do not leak raw Ukrainian or raw enum
        assert(T('Виключено') == 'Removed', T('Виключено'))
        assert(T('Відхилено') == 'Declined', T('Відхилено'))
        assert(T('Частково') == 'Partial', T('Частково'))
        assert(T('+ Моя анкета') == '+ My profile', T('+ Моя анкета'))
        assert(T('Вільні агенти (%d)') == 'Free Agents (%d)', T('Вільні агенти (%d)'))
        assert(T('Запросити в статик') == 'Invite to static', T('Запросити в статик'))
        assert(T('Зняти з вітрини') == 'Remove profile', T('Зняти з вітрини'))
        assert(T('Не вдалося доставити відповідь на запрошення (РЛ офлайн). Спробуйте ще раз.') ~= 'Не вдалося доставити відповідь на запрошення (РЛ офлайн). Спробуйте ще раз.')
    ''')
    ui_src = (ROOT / 'GuildStaticsUI.lua').read_text(encoding='utf-8')
    assert "declined = 'Відхилено'" in ui_src, 'STATUS_LABELS must include declined'


def test_free_agents_direct_stfa_spoofing_and_tombstone_ownership():
    lua = make_env(player_name='Listener')
    lua.execute('''
        local S = OldKraken.GuildStatics
        local G = OldKraken.GroupFinder
        local db = OldKraken.DB.statics.guilds['Forever\001Old Kraken']
        local now = GetServerTime()

        -- Legitimate profile for Victim (owner=Victim, name=Victim)
        S._applyIncomingFreeAgent('Victim', G._pack({
            'Victim', 'Victim', 'PR', '60', '010', '0000011', '19:00', '23:00', 'progress', 'Legit', '1', tostring(now), '1'
        }), false)
        assert(db.freeAgents['Victim'] ~= nil and db.freeAgents['Victim'].note == 'Legit')

        -- 1. Direct active STFA from sender=Attacker with owner=Attacker, name=Victim must be rejected
        S._applyIncomingFreeAgent('Attacker', G._pack({
            'Victim', 'Attacker', 'WR', '60', '001', '1000000', '19:00', '23:00', 'casual', 'Spoofed', '99', tostring(now + 10), '1'
        }), false)
        assert(db.freeAgents['Victim'] ~= nil and db.freeAgents['Victim'].note == 'Legit' and db.freeAgents['Victim'].owner == 'Victim',
            'Direct active STFA with spoofed name must not overwrite Victim')

        -- Also rejected when no existing profile exists (UnknownVictim)
        S._applyIncomingFreeAgent('Attacker', G._pack({
            'UnknownVictim', 'Attacker', 'WR', '60', '001', '1000000', '19:00', '23:00', 'casual', 'SpoofedNew', '1', tostring(now), '1'
        }), false)
        assert(db.freeAgents['UnknownVictim'] == nil, 'Direct active STFA with mismatched owner/name must be rejected')

        -- Relayed copy must not bypass owner/name alt-group check
        S._applyIncomingFreeAgent('Relayer', G._pack({
            'UnknownVictim', 'Attacker', 'WR', '60', '001', '1000000', '19:00', '23:00', 'casual', 'RelayedSpoof', '1', tostring(now), '1'
        }), true)
        assert(db.freeAgents['UnknownVictim'] == nil, 'Relayed STFA with mismatched owner/name must be rejected')

        -- 2. Direct delete from sender=Attacker with owner=Attacker, name=Victim must not delete Victim or create tombstone
        S._applyIncomingFreeAgent('Attacker', G._pack({
            'Victim', 'Attacker', 'WR', '60', '001', '1000000', '19:00', '23:00', 'casual', '', '99', tostring(now + 20), '0'
        }), false)
        assert(db.freeAgents['Victim'] ~= nil and db.freeAgents['Victim'].note == 'Legit', 'Spoofed delete must not remove Victim')
        assert(db.freeAgentTombstones['Victim'] == nil, 'Spoofed delete must not create tombstone for Victim')

        -- 3. Configure confirmed alt groups: { MainA, AltA } and { MainB, AltB }
        OldKraken.GuildRosterAlts = {
            GetMemberGroup = function(_, name)
                if name == 'MainA' or name == 'AltA' then
                    return { main = 'MainA', members = { 'MainA', 'AltA' } }
                end
                if name == 'MainB' or name == 'AltB' then
                    return { main = 'MainB', members = { 'MainB', 'AltB' } }
                end
                return nil
            end
        }

        -- Different alt groups rejected even when sender == owner
        S._applyIncomingFreeAgent('MainA', G._pack({
            'MainB', 'MainA', 'WR', '60', '001', '1000000', '19:00', '23:00', 'progress', 'CrossGroup', '1', tostring(now), '1'
        }), false)
        assert(db.freeAgents['MainB'] == nil, 'Different alt groups must be rejected even if sender == owner')

        -- Unknown alt group rejected even when sender == owner
        S._applyIncomingFreeAgent('MainA', G._pack({
            'Stranger', 'MainA', 'WR', '60', '001', '1000000', '19:00', '23:00', 'progress', 'UnknownGroup', '1', tostring(now), '1'
        }), false)
        assert(db.freeAgents['Stranger'] == nil, 'Unknown alt group must be rejected even if sender == owner')

        -- Same confirmed alt group accepted when sender is MainA (or AltA)
        S._applyIncomingFreeAgent('MainA', G._pack({
            'AltA', 'MainA', 'MG', '60', '001', '1000000', '19:00', '23:00', 'progress', 'ValidAlt', '1', tostring(now), '1'
        }), false)
        assert(db.freeAgents['AltA'] ~= nil and db.freeAgents['AltA'].note == 'ValidAlt' and db.freeAgents['AltA'].owner == 'MainA',
            'Confirmed alt group direct STFA must be accepted')

        -- 4. Tombstone ownership continuity: OwnerA deletes AltA -> tombstone owner=MainA, rev=2
        S._applyIncomingFreeAgent('AltA', G._pack({
            'AltA', 'MainA', 'MG', '60', '001', '1000000', '19:00', '23:00', 'progress', '', '2', tostring(now + 5), '0'
        }), false)
        assert(db.freeAgents['AltA'] == nil)
        assert(db.freeAgentTombstones['AltA'] ~= nil and db.freeAgentTombstones['AltA'].owner == 'MainA' and db.freeAgentTombstones['AltA'].rev == 2)

        -- OwnerB cannot bypass OwnerA tombstone with higher revision (even if AltA were somehow claimed by OwnerB)
        S._applyIncomingFreeAgent('MainB', G._pack({
            'AltA', 'MainB', 'MG', '60', '001', '1000000', '19:00', '23:00', 'progress', 'Hijack', '99', tostring(now + 50), '1'
        }), false)
        assert(db.freeAgents['AltA'] == nil, 'Different owner with higher rev must not bypass tombstone')
        assert(db.freeAgentTombstones['AltA'] ~= nil and db.freeAgentTombstones['AltA'].owner == 'MainA')

        -- Direct delete from another owner cannot overwrite OwnerA tombstone
        S._applyIncomingFreeAgent('MainB', G._pack({
            'AltA', 'MainB', 'MG', '60', '001', '1000000', '19:00', '23:00', 'progress', '', '99', tostring(now + 60), '0'
        }), false)
        assert(db.freeAgentTombstones['AltA'].rev == 2 and db.freeAgentTombstones['AltA'].owner == 'MainA',
            'Different owner must not overwrite existing tombstone')

        -- Confirmed same alt group with higher rev CAN supersede own tombstone
        S._applyIncomingFreeAgent('AltA', G._pack({
            'AltA', 'AltA', 'MG', '60', '001', '1000000', '19:00', '23:00', 'progress', 'Restored', '3', tostring(now + 70), '1'
        }), false)
        assert(db.freeAgents['AltA'] ~= nil and db.freeAgents['AltA'].note == 'Restored')
        assert(db.freeAgentTombstones['AltA'] == nil)

        -- 5. Legacy tombstone without owner: fail-closed, does not invent owner, cannot be superseded
        db.freeAgentTombstones['LegacyVictim'] = { rev = 1, deletedAt = now }
        S._applyIncomingFreeAgent('LegacyVictim', G._pack({
            'LegacyVictim', 'LegacyVictim', 'WR', '60', '001', '1000000', '19:00', '23:00', 'progress', 'Revive', '50', tostring(now + 100), '1'
        }), false)
        assert(db.freeAgents['LegacyVictim'] == nil, 'Legacy tombstone without owner must fail-closed on active STFA')
        assert(db.freeAgentTombstones['LegacyVictim'] ~= nil and db.freeAgentTombstones['LegacyVictim'].owner == nil and db.freeAgentTombstones['LegacyVictim'].rev == 1,
            'Legacy tombstone must not invent owner or be superseded')

        S._applyIncomingFreeAgent('LegacyVictim', G._pack({
            'LegacyVictim', 'LegacyVictim', 'WR', '60', '001', '1000000', '19:00', '23:00', 'progress', '', '51', tostring(now + 110), '0'
        }), false)
        assert(db.freeAgentTombstones['LegacyVictim'].owner == nil and db.freeAgentTombstones['LegacyVictim'].rev == 1,
            'Legacy tombstone without owner must not be overwritten by delete')
    ''')


def test_reserve_beyond_40_main_caps_and_transitions():
    rl_lua = make_env('Лидер')
    rl_lua.execute('''
        local S = OldKraken.GuildStatics
        local comm = OldKraken.Communication
        local sentProtos = {}
        local origSend = comm.SendProtocol
        comm.SendProtocol = function(self, kind, payload, target)
            sentProtos[#sentProtos + 1] = { kind = kind, payload = payload, target = target }
            return origSend(self, kind, payload, target)
        end

        -- Check 10, 20, 40 main caps with reserve beyond 40
        for _, cap in ipairs({ 10, 20, 40 }) do
            local roster = {}
            for i = 1, cap do
                roster[i] = { name = 'M' .. cap .. '_' .. i, classFile = 'WARRIOR', role = 'D' }
            end
            for i = 1, 45 - cap do
                roster[#roster + 1] = { name = 'R' .. cap .. '_' .. i, classFile = 'MAGE', role = 'H', reserve = true }
            end
            local s, err = S:SaveStatic({
                name = 'Static ' .. cap, size = cap, style = 'progress', loot = 'MS > OS',
                days = { 'Пн' }, timeStart = '20:00', timeEnd = '23:00',
                open = true, needs = { T = 0, H = 0, D = 0 }, desc = '', roster = roster,
            })
            assert(s ~= nil, err)
            local mainCnt, resCnt, totCnt = S:GetRosterCounts(s)
            assert(mainCnt == cap and resCnt == (45 - cap) and totCnt == 45,
                'Expected ' .. cap .. ' main and ' .. (45 - cap) .. ' reserve')

            -- Cannot promote reserve to main while main is at cap
            local okPromote, errPromote = S:SetRosterMemberReserve(s.id, 'R' .. cap .. '_1', false)
            assert(okPromote == false and errPromote == 'main_full', tostring(errPromote))

            -- Moving a main member to reserve frees a main slot
            local okDemote, errDemote = S:SetRosterMemberReserve(s.id, 'M' .. cap .. '_1', true)
            assert(okDemote == true, errDemote)
            mainCnt, resCnt, totCnt = S:GetRosterCounts(s)
            assert(mainCnt == cap - 1 and resCnt == (45 - cap + 1) and totCnt == 45)

            -- Now reserve member can be promoted to main
            local okPromote2, errPromote2 = S:SetRosterMemberReserve(s.id, 'R' .. cap .. '_1', false)
            assert(okPromote2 == true, errPromote2)
            mainCnt, resCnt, totCnt = S:GetRosterCounts(s)
            assert(mainCnt == cap and resCnt == (45 - cap) and totCnt == 45)

            -- Clean up static to stay under MAX_STATICS
            S:DeleteStatic(s.id)
        end
    ''')


def test_legacy_payload_276_and_decoder_limits():
    lua = make_env('Лидер')
    lua.execute('''
        local S = OldKraken.GuildStatics
        local G = OldKraken.GroupFinder

        -- Legacy format (17 + N*3 fields, no reserveBits): 276 entries fit in 2560 B
        local fields = {
            '1', 'A', 'L', '40', 'casual', 'M', '1000000', '20:00', '23:00',
            '1', '0', '0', '0', '', '1', '0', '276'
        }
        for i = 1, 276 do
            fields[#fields + 1] = 'a'
            fields[#fields + 1] = 'W'
            fields[#fields + 1] = 'D'
        end
        local payload = G._pack(fields)
        assert(#payload <= 2560, '276 legacy payload must fit 2560 B, got ' .. #payload)
        local decoded, isLegacy = S._decodeStatic(payload)
        assert(decoded ~= nil and isLegacy == true and #decoded.roster == 276,
            'Decoder must accept 276-entry legacy payload')

        -- Malformed field count must be rejected before roster loop
        fields[#fields + 1] = 'extra'
        local badPayload = G._pack(fields)
        if #badPayload <= 2560 then
            assert(S._decodeStatic(badPayload) == nil, 'Malformed field count must fail')
        end
    ''')


def test_writer_validation_and_precommit_atomicity():
    rl_lua = make_env('Лидер')
    rl_lua.execute('''
        local S = OldKraken.GuildStatics
        local comm = OldKraken.Communication
        local sentProtos = {}
        local origSend = comm.SendProtocol
        comm.SendProtocol = function(self, kind, payload, target)
            sentProtos[#sentProtos + 1] = { kind = kind, payload = payload, target = target }
            return origSend(self, kind, payload, target)
        end
        local db = OldKraken.DB.statics.guilds['Forever\001Old Kraken']

        -- 1. SaveStatic rejects invalid / sparse / >248 rosters without mutating storage or comm
        comm.queue = {}
        local sSparse, errSparse = S:SaveStatic({
            name = 'Sparse', size = 20, style = 'progress', loot = 'MS',
            days = { 'Пн' }, timeStart = '20:00', timeEnd = '23:00',
            roster = { [1] = { name = 'A', role = 'D' }, [3] = { name = 'B', role = 'D' } },
        })
        assert(sSparse == nil and errSparse == 'invalid_roster', tostring(errSparse))
        assert(next(db.items) == nil and #comm.queue == 0)

        local over248 = {}
        for i = 1, 249 do
            over248[i] = { name = 'P' .. i, role = 'D' }
        end
        local sOver, errOver = S:SaveStatic({
            name = 'Over248', size = 40, style = 'progress', loot = 'MS',
            days = { 'Пн' }, timeStart = '20:00', timeEnd = '23:00',
            roster = over248,
        })
        assert(sOver == nil and errOver == 'too_large', tostring(errOver))
        assert(next(db.items) == nil and #comm.queue == 0)

        -- 2. Build a static near the 2560 B payload limit so adding one more entry fails encodeStatic
        local nearRoster = {}
        for i = 1, 40 do
            nearRoster[i] = { name = 'MainMember_' .. string.format('%02d', i) .. '_LongName', classFile = 'DEATHKNIGHT', role = 'D' }
        end
        local s, err = S:SaveStatic({
            name = string.rep('А', 30), size = 40, style = 'hardcore', loot = 'SR + MS>OS Loot Council',
            days = { 'Пн', 'Вт', 'Ср', 'Чт', 'Пт', 'Сб', 'Нд' }, timeStart = '20:00', timeEnd = '23:30',
            open = true, needs = { T = 2, H = 6, D = 12 }, desc = string.rep('Б', 90),
            roster = nearRoster,
        })
        assert(s ~= nil, err)
        -- Pad reserve entries until the next addition would exceed 2560 B
        local idx = 1
        while true do
            local candidate = {
                id = s.id, name = s.name, rl = s.rl, size = s.size, style = s.style, loot = s.loot,
                days = s.days, timeStart = s.timeStart, timeEnd = s.timeEnd, open = s.open,
                needs = s.needs, desc = s.desc, rev = s.rev, updatedAt = s.updatedAt,
                roster = {},
            }
            for k, m in ipairs(s.roster) do candidate.roster[k] = m end
            candidate.roster[#candidate.roster + 1] = {
                name = 'BenchLong_' .. string.format('%03d', idx) .. '_ExtraCharsForSize',
                classFile = 'DEATHKNIGHT', role = 'D', reserve = true,
            }
            if not S._encodeStatic(candidate) then break end
            s.roster[#s.roster + 1] = candidate.roster[#candidate.roster]
            idx = idx + 1
        end
        local beforeLen = #s.roster
        local beforeRev = s.rev

        -- 2a. DecideApplication fails closed without mutating inbox, appDecisions, roster, or comm
        comm.queue = {}
        local appId = 'app_too_large'
        db.inboxApps[appId] = {
            id = appId, staticId = s.id, applicant = 'NewReserve_LongName_TooBigForPayload',
            sentBy = 'NewReserve', classFile = 'MAGE', role = 'D', attendance = 'reserve',
            status = 'pending', updatedAt = 1000,
        }
        local okApp, errApp = S:DecideApplication(appId, 'accepted')
        assert(okApp == false and errApp == 'too_large', tostring(errApp))
        assert(#s.roster == beforeLen and s.rev == beforeRev)
        assert(db.inboxApps[appId] ~= nil and db.inboxApps[appId].status == 'pending')
        assert(db.appDecisions[appId] == nil)
        assert(#comm.queue == 0)

        -- 2b. _applyIncomingFaInviteResponse fails closed without mutating sentFaInvites, roster, or comm
        local invKey = s.id .. '\001FaTooBig_LongName_ExtraChars'
        db.sentFaInvites[invKey] = {
            id = 'inv_too_large', staticId = s.id, targetName = 'FaTooBig_LongName_ExtraChars',
            targetOwner = 'FaTooBig', classFile = 'PRIEST', role = 'H', reserve = true,
            status = 'pending', updatedAt = 1000,
        }
        local invPayload = OldKraken.GroupFinder._pack({ 'inv_too_large', s.id, 'FaTooBig_LongName_ExtraChars', 'accepted' })
        local okInv, errInv = S._applyIncomingFaInviteResponse('FaTooBig', invPayload)
        assert(okInv == false and errInv == 'too_large', tostring(errInv))
        assert(db.sentFaInvites[invKey].status == 'pending')
        assert(#s.roster == beforeLen and s.rev == beforeRev)
        assert(#comm.queue == 0)

        -- 2c. SetRosterMemberReserve fails closed if candidate exceeds 2560 B
        -- Force s.rev to 999999999999 and inflate desc slightly in-memory to test SetRosterMemberReserve / RemoveRosterMember atomicity
        s.desc = string.rep('В', 180)
        local testPayload = S._encodeStatic(s)
        while testPayload do
            s.roster[#s.roster + 1] = { name = 'Pad_' .. #s.roster .. '_LongNamePadding', classFile = 'MAGE', role = 'D', reserve = true }
            testPayload = S._encodeStatic(s)
        end
        local overLen = #s.roster
        local overRev = s.rev
        local okRes, errRes = S:SetRosterMemberReserve(s.id, s.roster[1].name, true)
        assert(okRes == false and errRes == 'too_large', tostring(errRes))
        assert(s.roster[1].reserve == nil and s.rev == overRev and #comm.queue == 0)

        -- 2d. RemoveRosterMember fails closed if remaining static still exceeds 2560 B
        local okRem, errRem = S:RemoveRosterMember(s.id, s.roster[1].name)
        assert(okRem == false and errRem == 'too_large', tostring(errRem))
        assert(#s.roster == overLen and s.rev == overRev and #comm.queue == 0)
    ''')


def test_legacy_rl_40_cap_compatibility():
    pl_lua = make_env('Гравець')
    pl_lua.execute('''
        local S = OldKraken.GuildStatics
        local G = OldKraken.GroupFinder
        local db = OldKraken.DB.statics.guilds['Forever\001Old Kraken']

        local roster40 = {}
        for i = 1, 40 do
            roster40[i] = { name = 'OldM' .. i, classFile = 'WARRIOR', role = 'D' }
        end
        local snap40 = {
            id = 'st_old_rl', name = 'Old RL Static', rl = 'СтарийРЛ', size = 40,
            style = 'progress', loot = 'MS', days = { 'Пн' }, timeStart = '20:00', timeEnd = '23:00',
            open = true, needs = { T = 0, H = 0, D = 0 }, desc = '', roster = roster40, rev = 1, updatedAt = 1000,
        }
        OldKraken.Communication.handlers['STNEW']('СтарийРЛ', 'GUILD', S._encodeStatic(snap40))

        local appKey = 'st_old_rl\001Гравець'
        db.myApps[appKey] = {
            id = 'app_old_1', staticId = 'st_old_rl', applicant = 'Гравець',
            status = 'accepted', updatedAt = 1001,
        }

        -- Legacy-capped STUPD with exactly 40 entries (applicant omitted) must keep accepted status
        snap40.rev = 2
        snap40.updatedAt = 1002
        OldKraken.Communication.handlers['STUPD']('СтарийРЛ', 'GUILD', S._encodeStatic(snap40))
        local myApp = S:GetMyAppFor('st_old_rl', 'Гравець')
        assert(myApp and myApp.status == 'accepted', 'Legacy 40-capped STUPD must keep reserve app accepted')

        -- Non-capped STUPD with 41 entries (applicant omitted) marks removed
        snap40.roster[41] = { name = 'OtherReserve', classFile = 'MAGE', role = 'D', reserve = true }
        snap40.rev = 3
        snap40.updatedAt = 1003
        OldKraken.Communication.handlers['STUPD']('СтарийРЛ', 'GUILD', S._encodeStatic(snap40))
        myApp = S:GetMyAppFor('st_old_rl', 'Гравець')
        assert(myApp and myApp.status == 'removed', '41-entry STUPD without applicant must mark removed')
    ''')


def test_item_level_free_agents_and_applications():
    lua = make_env('Гравець')
    lua.execute('''
        -- Distinct overall (52.4 -> 52) vs equipped (43.625 -> 44) to prove equipped is chosen
        function GetAverageItemLevel() return 52.4, 43.625, 52.4 end
        local S = OldKraken.GuildStatics
        local comm = OldKraken.Communication
        comm.rosterVersions['Лидер'] = '0.5.18-alpha.1'
        local sentProtos = {}
        local origSend = comm.SendProtocol
        comm.SendProtocol = function(self, kind, payload, target)
            sentProtos[#sentProtos + 1] = { kind = kind, payload = payload, target = target }
            return origSend(self, kind, payload, target)
        end

        -- Alt group so Гравець can publish for Твінк too
        OldKraken.GuildRosterAlts = {
            GetMemberGroup = function(_, name)
                if name == 'Гравець' or name == 'Твінк' then
                    return { members = { 'Гравець', 'Твінк' } }
                end
                return nil
            end
        }

        -- 1. PublishFreeAgent for current identity captures equipped ilvl (44, not overall 52)
        --    and sends 13-field STFA + 4-field STFAILVL
        local faSelf = S:PublishFreeAgent({
            name = 'Гравець',
            classFile = 'MAGE',
            level = 60,
            roles = { 'D' },
            days = { 'Пн' },
            timeStart = '19:00',
            timeEnd = '23:00',
            style = 'progress',
            note = 'LF static',
        })
        assert(faSelf and faSelf.ilvl == 44, 'own free agent must pick equipped ilvl (44), not overall (52)')

        local lastStfa, lastStfaIlvl = nil, nil
        for _, m in ipairs(sentProtos) do
            if m.kind == 'STFA' then lastStfa = m.payload end
            if m.kind == 'STFAILVL' then lastStfaIlvl = m.payload end
        end
        assert(lastStfa ~= nil, 'STFA payload sent')
        assert(#OldKraken.GroupFinder._unpackFields(lastStfa, 20) == 13, 'STFA base payload must remain 13 fields')
        assert(lastStfaIlvl ~= nil, 'STFAILVL sidecar sent')
        assert(#OldKraken.GroupFinder._unpackFields(lastStfaIlvl, 10) == 4, 'STFAILVL sidecar must have 4 fields')

        -- 2. PublishFreeAgent for an alt must NOT copy current character ilvl and must NOT send STFAILVL
        sentProtos = {}
        local faAlt = S:PublishFreeAgent({
            name = 'Твінк',
            classFile = 'WARRIOR',
            level = 58,
            roles = { 'T' },
            days = { 'Вт' },
            timeStart = '20:00',
            timeEnd = '23:00',
            style = 'casual',
            note = '',
        })
        assert(faAlt and faAlt.ilvl == nil, 'alt free agent must not inherit logged-in char ilvl')
        local altStfa, altStfaIlvl = nil, nil
        for _, m in ipairs(sentProtos) do
            if m.kind == 'STFA' then altStfa = m.payload end
            if m.kind == 'STFAILVL' then altStfaIlvl = m.payload end
        end
        assert(altStfa ~= nil and #OldKraken.GroupFinder._unpackFields(altStfa, 20) == 13, 'alt STFA sent with 13 fields')
        assert(altStfaIlvl == nil, 'STFAILVL must not be sent when ilvl is nil')

        -- RemoveFreeAgent tombstone must NOT send STFAILVL
        sentProtos = {}
        assert(S:RemoveFreeAgent('Гравець') == true, 'RemoveFreeAgent succeeds')
        local tombStfa, tombIlvl = nil, nil
        for _, m in ipairs(sentProtos) do
            if m.kind == 'STFA' then tombStfa = m.payload end
            if m.kind == 'STFAILVL' then tombIlvl = m.payload end
        end
        assert(tombStfa ~= nil and #OldKraken.GroupFinder._unpackFields(tombStfa, 20) == 13, 'tombstone STFA has 13 fields')
        assert(tombIlvl == nil, 'tombstone must not send STFAILVL')

        -- 3. Receiver decodes 13-field STFA (without ilvl) and applies valid STFAILVL sidecar
        local otherFaPayload = OldKraken.GroupFinder._pack({
            'ІншийАгент', 'ІншийАгент', 'PR', '60', '010', '1000000',
            '19:00', '23:00', 'progress', 'hi', '1', tostring(GetServerTime()), '1'
        })
        S._applyIncomingFreeAgent('ІншийАгент', otherFaPayload, false)
        local otherIlvlPayload = OldKraken.GroupFinder._pack({ 'ІншийАгент', 'ІншийАгент', '1', '46' })
        S._applyIncomingFreeAgentIlvl('ІншийАгент', otherIlvlPayload)

        local legacyPayload = OldKraken.GroupFinder._pack({
            'СтарийАгент', 'СтарийАгент', 'PR', '60', '010', '1000000',
            '19:00', '23:00', 'progress', 'legacy', '1', tostring(GetServerTime()), '1'
        })
        S._applyIncomingFreeAgent('СтарийАгент', legacyPayload, false)
        local list = S:GetFreeAgents({})
        local gotOther, gotLegacy
        for _, item in ipairs(list) do
            if item.name == 'ІншийАгент' then gotOther = item end
            if item.name == 'СтарийАгент' then gotLegacy = item end
        end
        assert(gotOther and gotOther.ilvl == 46, 'STFAILVL updates matching FA profile')
        assert(gotLegacy and gotLegacy.ilvl == nil, '13-field STFA without sidecar decodes cleanly without ilvl')

        -- Reject 14-field STFA (strict 13-field decoder)
        local bad14Payload = OldKraken.GroupFinder._pack({
            'ПоганийАгент', 'ПоганийАгент', 'PR', '60', '010', '1000000',
            '19:00', '23:00', 'progress', 'bad', '1', tostring(GetServerTime()), '1', '44'
        })
        S._applyIncomingFreeAgent('ПоганийАгент', bad14Payload, false)
        for _, item in ipairs(S:GetFreeAgents({})) do
            assert(item.name ~= 'ПоганийАгент', '14-field STFA must be rejected by strict 13-field decoder')
        end

        -- 4. SubmitApplication to remote RL sends 9-field STAPP + 4-field STAPPILVL for self,
        --    and only 9-field STAPP (no STAPPILVL) for alt
        local remoteStaticPayload = S._encodeStatic({
            id = 'st_rem_1', name = 'Віддалений', rl = 'Лидер', size = 20,
            style = 'progress', loot = 'MS > OS', days = { 'Пн' }, timeStart = '20:00', timeEnd = '23:00',
            open = true, needs = { T = 2, H = 4, D = 10 }, desc = '', roster = {}, rev = 1, updatedAt = GetServerTime(),
        })
        comm.handlers['STNEW']('Лидер', 'GUILD', remoteStaticPayload)

        sentProtos = {}
        local okRemSelf, appIdRemSelf = S:SubmitApplication('st_rem_1', {
            applicant = 'Гравець', classFile = 'MAGE', level = 60, role = 'D', attendance = 'full', note = 'hi',
        })
        assert(okRemSelf, 'remote self application submitted')
        local stappMsg, stappIlvlMsg
        for _, m in ipairs(sentProtos) do
            if m.kind == 'STAPP' then stappMsg = m end
            if m.kind == 'STAPPILVL' then stappIlvlMsg = m end
        end
        assert(stappMsg and stappMsg.target == 'Лидер', 'STAPP sent to RL')
        assert(#OldKraken.GroupFinder._unpackFields(stappMsg.payload, 20) == 9, 'STAPP base payload must remain 9 fields')
        assert(stappIlvlMsg and stappIlvlMsg.target == 'Лидер', 'STAPPILVL sent to same RL')
        local appIlvlFields = OldKraken.GroupFinder._unpackFields(stappIlvlMsg.payload, 10)
        assert(#appIlvlFields == 4 and appIlvlFields[1] == appIdRemSelf and appIlvlFields[2] == 'st_rem_1' and appIlvlFields[3] == 'Гравець' and appIlvlFields[4] == '44',
            'STAPPILVL must carry {appId, staticId, applicant, ilvl}')

        sentProtos = {}
        local okRemAlt, appIdRemAlt = S:SubmitApplication('st_rem_1', {
            applicant = 'Твінк', classFile = 'WARRIOR', level = 58, role = 'T', attendance = 'full', note = 'alt',
        })
        assert(okRemAlt, 'remote alt application submitted')
        local altStappMsg, altStappIlvlMsg
        for _, m in ipairs(sentProtos) do
            if m.kind == 'STAPP' then altStappMsg = m end
            if m.kind == 'STAPPILVL' then altStappIlvlMsg = m end
        end
        assert(altStappMsg and #OldKraken.GroupFinder._unpackFields(altStappMsg.payload, 20) == 9, 'alt STAPP sent with 9 fields')
        assert(altStappIlvlMsg == nil, 'STAPPILVL must not be sent when ilvl is nil')

        -- 5. Own static SubmitApplication + incoming 9-field STAPP + STAPPILVL sidecar
        local st = S:SaveStatic({
            name = 'Статик ІЛВЛ', size = 20, style = 'progress', loot = 'MS > OS',
            days = { 'Пн' }, timeStart = '20:00', timeEnd = '23:00',
            needs = { T = 2, H = 4, D = 10 }, open = true,
        })
        local okSelf = S:SubmitApplication(st.id, {
            applicant = 'Гравець', classFile = 'MAGE', level = 60, role = 'D', attendance = 'full', note = 'hi',
        })
        assert(okSelf, 'self application submitted')
        local okAlt = S:SubmitApplication(st.id, {
            applicant = 'Твінк', classFile = 'WARRIOR', level = 58, role = 'T', attendance = 'full', note = 'alt',
        })
        assert(okAlt, 'alt application submitted')

        local baseStapp = OldKraken.GroupFinder._pack({
            'ap_mod_1', st.id, 'Модерн', 'MAGE', '60', 'D', 'full', 'note', tostring(GetServerTime())
        })
        local legStapp = OldKraken.GroupFinder._pack({
            'ap_leg_1', st.id, 'Легасі', 'PRIEST', '60', 'H', 'full', 'note', tostring(GetServerTime())
        })
        comm.handlers['STAPP']('Модерн', 'WHISPER', baseStapp)
        comm.handlers['STAPPILVL']('Модерн', 'WHISPER', OldKraken.GroupFinder._pack({ 'ap_mod_1', st.id, 'Модерн', '47' }))
        comm.handlers['STAPP']('Легасі', 'WHISPER', legStapp)

        local inboxByApplicant = {}
        for _, app in ipairs(S:GetInboxForStatic(st.id)) do inboxByApplicant[app.applicant] = app end
        assert(inboxByApplicant['Гравець'] and inboxByApplicant['Гравець'].ilvl == 44, 'inbox app preserves ilvl 44')
        assert(inboxByApplicant['Твінк'] and inboxByApplicant['Твінк'].ilvl == nil, 'alt inbox app has nil ilvl')
        assert(inboxByApplicant['Модерн'] and inboxByApplicant['Модерн'].ilvl == 47, '9-field STAPP + STAPPILVL sets ilvl 47')
        assert(inboxByApplicant['Легасі'] and inboxByApplicant['Легасі'].ilvl == nil, '9-field STAPP without sidecar decodes cleanly')
    ''')


def test_item_level_sidecar_compatibility_and_security():
    # 1. Verify Communication routing, priority, and WHISPER_ONLY_KINDS
    lua = make_env('Гравець')
    lua.execute('''
        local comm = OldKraken.Communication
        function GetAverageItemLevel() return 50.0, 45.0, 50.0 end
        local S = OldKraken.GuildStatics
        comm.rosterVersions['Лидер'] = '0.5.18-alpha.1'
        comm.rosterPresence['Лидер'] = GetTime()
        comm.rosterPresence['Зловмисник'] = GetTime()

        -- STAPPILVL on GUILD must be rejected by OnAddonMessage (WHISPER_ONLY_KINDS)
        local st = S:SaveStatic({
            name = 'Секюр Статик', size = 20, style = 'progress', loot = 'MS > OS',
            days = { 'Пн' }, timeStart = '20:00', timeEnd = '23:00',
            needs = { T = 2, H = 4, D = 10 }, open = true,
        })
        comm.handlers['STAPP']('Заявник', 'WHISPER', OldKraken.GroupFinder._pack({
            'ap_sec_1', st.id, 'Заявник', 'MAGE', '60', 'D', 'full', 'hi', tostring(GetServerTime())
        }))

        -- Simulate GUILD-channel GF2^STAPPILVL delivery: must be ignored
        local hex = ''
        local raw = OldKraken.GroupFinder._pack({ 'ap_sec_1', st.id, 'Заявник', '99' })
        for i = 1, #raw do hex = hex .. string.format('%02X', raw:byte(i)) end
        comm:OnAddonMessage('OLDKRKN', 'GF2^STAPPILVL^id1^1^1^' .. hex, 'GUILD', 'Заявник')
        local inbox = S:GetInboxForStatic(st.id)
        assert(inbox[1] and inbox[1].ilvl == nil, 'STAPPILVL via GUILD must be rejected')

        -- Spoofed sender on STAPPILVL (not app.sentBy) must not update ilvl
        comm.handlers['STAPPILVL']('Зловмисник', 'WHISPER', OldKraken.GroupFinder._pack({ 'ap_sec_1', st.id, 'Заявник', '99' }))
        assert(inbox[1].ilvl == nil, 'STAPPILVL from wrong sender must not update ilvl')

        -- Mismatched appId / staticId / applicant must not update ilvl
        comm.handlers['STAPPILVL']('Заявник', 'WHISPER', OldKraken.GroupFinder._pack({ 'ap_wrong', st.id, 'Заявник', '48' }))
        comm.handlers['STAPPILVL']('Заявник', 'WHISPER', OldKraken.GroupFinder._pack({ 'ap_sec_1', 'st_wrong', 'Заявник', '48' }))
        comm.handlers['STAPPILVL']('Заявник', 'WHISPER', OldKraken.GroupFinder._pack({ 'ap_sec_1', st.id, 'Інший', '48' }))
        assert(inbox[1].ilvl == nil, 'mismatched STAPPILVL correlation must not update ilvl')

        -- Invalid ilvl values must not update ilvl
        for _, bad in ipairs({ '', '0', '-5', '1000', 'abc' }) do
            comm.handlers['STAPPILVL']('Заявник', 'WHISPER', OldKraken.GroupFinder._pack({ 'ap_sec_1', st.id, 'Заявник', bad }))
        end
        assert(inbox[1].ilvl == nil, 'invalid ilvl in STAPPILVL must not update ilvl')

        -- Non-existent app must not be created by STAPPILVL
        comm.handlers['STAPPILVL']('Заявник', 'WHISPER', OldKraken.GroupFinder._pack({ 'ap_ghost', st.id, 'Привид', '48' }))
        assert(#S:GetInboxForStatic(st.id) == 1, 'STAPPILVL must not create application')

        -- Valid STAPPILVL updates ilvl, and duplicate STAPPILVL does not duplicate app
        comm.handlers['STAPPILVL']('Заявник', 'WHISPER', OldKraken.GroupFinder._pack({ 'ap_sec_1', st.id, 'Заявник', '48' }))
        comm.handlers['STAPPILVL']('Заявник', 'WHISPER', OldKraken.GroupFinder._pack({ 'ap_sec_1', st.id, 'Заявник', '48' }))
        assert(#S:GetInboxForStatic(st.id) == 1 and inbox[1].ilvl == 48, 'valid STAPPILVL updates exact app without duplication')

        -- Accept/reject still works even if sidecar was never received
        comm.handlers['STAPP']('БезСайдкара', 'WHISPER', OldKraken.GroupFinder._pack({
            'ap_no_ilvl', st.id, 'БезСайдкара', 'PRIEST', '60', 'H', 'full', 'hi', tostring(GetServerTime())
        }))
        local okDec = S:DecideApplication('ap_no_ilvl', 'accepted')
        assert(okDec == true, 'RL can accept application without STAPPILVL sidecar')

        -- 2. Drop of STAPPILVL must NOT reset app.commId / app.delivery or schedule retry
        local remStatic = S._encodeStatic({
            id = 'st_drop_1', name = 'РЛСтатик', rl = 'Лидер', size = 20,
            style = 'progress', loot = 'MS > OS', days = { 'Пн' }, timeStart = '20:00', timeEnd = '23:00',
            open = true, needs = { T = 2, H = 4, D = 10 }, desc = '', roster = {}, rev = 1, updatedAt = GetServerTime(),
        })
        comm.handlers['STNEW']('Лидер', 'GUILD', remStatic)
        local sentIds = {}
        local origSend = comm.SendProtocol
        comm.SendProtocol = function(self, kind, payload, target)
            local ok, cid = origSend(self, kind, payload, target)
            sentIds[kind] = cid
            return ok, cid
        end
        local okApp, appId = S:SubmitApplication('st_drop_1', {
            applicant = 'Гравець', classFile = 'MAGE', level = 60, role = 'D', attendance = 'full', note = 'test',
        })
        assert(okApp and sentIds['STAPP'] and sentIds['STAPPILVL'], 'both STAPP and STAPPILVL queued')
        local myApp = S:GetMyAppFor('st_drop_1', 'Гравець')
        assert(myApp.commId == sentIds['STAPP'], 'app.commId must track STAPP, not STAPPILVL')
        assert(myApp.delivery == 'sent', 'app.delivery is sent')

        OldKraken:Fire('COMM_WHISPER_DROPPED', 'STAPPILVL', 'Лидер', 'whisper_dropped', sentIds['STAPPILVL'])
        assert(myApp.commId == sentIds['STAPP'] and myApp.delivery == 'sent',
            'dropping STAPPILVL must not alter STAPP commId or delivery state')

        -- When SendProtocol for STAPP fails (RL offline), STAPPILVL must NOT be sent
        comm.SendProtocol = origSend
        local calledKinds = {}
        comm.SendProtocol = function(self, kind, payload, target)
            calledKinds[kind] = (calledKinds[kind] or 0) + 1
            return false, 'whisper unavailable'
        end
        local remStatic2 = S._encodeStatic({
            id = 'st_off_1', name = 'ОфлайнСтатик', rl = 'Офлайн', size = 20,
            style = 'progress', loot = 'MS > OS', days = { 'Пн' }, timeStart = '20:00', timeEnd = '23:00',
            open = true, needs = { T = 2, H = 4, D = 10 }, desc = '', roster = {}, rev = 1, updatedAt = GetServerTime(),
        })
        comm.handlers['STNEW']('Офлайн', 'GUILD', remStatic2)
        S:SubmitApplication('st_off_1', {
            applicant = 'Гравець', classFile = 'MAGE', level = 60, role = 'D', attendance = 'full', note = 'off',
        })
        assert(not calledKinds['STAPPILVL'], 'STAPPILVL must not be sent when STAPP fails or RL is offline')
        comm.SendProtocol = origSend

        -- 3. STFAILVL authority, correlation, and relay rules
        -- Non-existent FA must not be created by STFAILVL
        S._applyIncomingFreeAgentIlvl('Агент1', OldKraken.GroupFinder._pack({ 'Агент1', 'Агент1', '1', '45' }))
        assert(not OldKraken.DB.statics.guilds['Forever\001Old Kraken'].freeAgents['Агент1'],
            'STFAILVL must not create non-existent FA')

        -- Authoritative FA: only owner/name/alt-group can update, exact rev+owner required
        S._applyIncomingFreeAgent('Агент1', OldKraken.GroupFinder._pack({
            'Агент1', 'Агент1', 'MG', '60', '001', '1000000',
            '19:00', '23:00', 'progress', 'note', '2', tostring(GetServerTime()), '1'
        }), false)
        -- Wrong rev / wrong owner / unauthorized sender / invalid ilvl
        S._applyIncomingFreeAgentIlvl('Агент1', OldKraken.GroupFinder._pack({ 'Агент1', 'Агент1', '1', '45' }))
        S._applyIncomingFreeAgentIlvl('Агент1', OldKraken.GroupFinder._pack({ 'Агент1', 'Агент1', '3', '45' }))
        S._applyIncomingFreeAgentIlvl('Агент1', OldKraken.GroupFinder._pack({ 'Агент1', 'Чужий', '2', '45' }))
        S._applyIncomingFreeAgentIlvl('Чужий', OldKraken.GroupFinder._pack({ 'Агент1', 'Агент1', '2', '45' }))
        S._applyIncomingFreeAgentIlvl('Агент1', OldKraken.GroupFinder._pack({ 'Агент1', 'Агент1', '2', '0' }))
        local fa1 = OldKraken.DB.statics.guilds['Forever\001Old Kraken'].freeAgents['Агент1']
        assert(fa1 and fa1.ilvl == nil, 'invalid/mismatched/unauthorized STFAILVL must not update authoritative FA')

        -- Valid STFAILVL updates authoritative FA; duplicate does not duplicate
        S._applyIncomingFreeAgentIlvl('Агент1', OldKraken.GroupFinder._pack({ 'Агент1', 'Агент1', '2', '45' }))
        S._applyIncomingFreeAgentIlvl('Агент1', OldKraken.GroupFinder._pack({ 'Агент1', 'Агент1', '2', '45' }))
        assert(fa1.ilvl == 45, 'valid STFAILVL updates authoritative FA')

        -- Relayed FA: accepts STFAILVL from valid non-owner/non-alt relayer, rejects from owner/alt
        S._applyIncomingFreeAgent('Ретранслятор', OldKraken.GroupFinder._pack({
            'РелейАгент', 'РелейАгент', 'WR', '60', '100', '1000000',
            '19:00', '23:00', 'casual', 'rel', '1', tostring(GetServerTime()), '1'
        }), true)
        local faRel = OldKraken.DB.statics.guilds['Forever\001Old Kraken'].freeAgents['РелейАгент']
        assert(faRel and faRel.relayed == true and faRel.ilvl == nil, 'relayed FA starts with nil ilvl')
        S._applyIncomingFreeAgentIlvl('РелейАгент', OldKraken.GroupFinder._pack({ 'РелейАгент', 'РелейАгент', '1', '51' }))
        assert(faRel.ilvl == nil, 'relayed FA must reject STFAILVL from owner when fa.relayed is true')
        S._applyIncomingFreeAgentIlvl('Ретранслятор', OldKraken.GroupFinder._pack({ 'РелейАгент', 'РелейАгент', '1', '51' }))
        assert(faRel.ilvl == 51, 'relayed FA accepts STFAILVL from valid non-owner guild relayer')

        -- 4. 0.5.17 compatibility simulation: 0.5.17 drops STFAILVL on GUILD and ignores STAPPILVL on WHISPER
        --    while accepting 13-field STFA and 9-field STAPP
        local legacyAccepted = { stfa = nil, stapp = nil, droppedGuild = 0, ignoredWhisper = 0 }
        local legacyValidTypes = { STFA = true, STFARELAY = true, STAPP = true }
        local legacyUnicast = { STAPP = true }
        local function simulate0517Receive(kind, channel, payload)
            if channel == 'GUILD' then
                if not legacyValidTypes[kind] then
                    legacyAccepted.droppedGuild = legacyAccepted.droppedGuild + 1
                    return
                end
                if kind == 'STFA' then
                    local f = OldKraken.GroupFinder._unpackFields(payload, 13)
                    if f and #f == 13 then legacyAccepted.stfa = f end
                end
            elseif channel == 'WHISPER' then
                if not legacyUnicast[kind] then
                    legacyAccepted.ignoredWhisper = legacyAccepted.ignoredWhisper + 1
                    return
                end
                if kind == 'STAPP' then
                    local f = OldKraken.GroupFinder._unpackFields(payload, 9)
                    if f and #f == 9 then legacyAccepted.stapp = f end
                end
            end
        end
        simulate0517Receive('STFA', 'GUILD', OldKraken.GroupFinder._pack({
            'Гравець', 'Гравець', 'MG', '60', '001', '1000000', '19:00', '23:00', 'progress', 'hi', '1', tostring(GetServerTime()), '1'
        }))
        simulate0517Receive('STFAILVL', 'GUILD', OldKraken.GroupFinder._pack({ 'Гравець', 'Гравець', '1', '45' }))
        simulate0517Receive('STAPP', 'WHISPER', OldKraken.GroupFinder._pack({
            'ap_1', 'st_1', 'Гравець', 'MAGE', '60', 'D', 'full', 'hi', tostring(GetServerTime())
        }))
        simulate0517Receive('STAPPILVL', 'WHISPER', OldKraken.GroupFinder._pack({ 'ap_1', 'st_1', 'Гравець', '45' }))
        assert(legacyAccepted.stfa ~= nil and #legacyAccepted.stfa == 13, '0.5.17 accepts 13-field STFA')
        assert(legacyAccepted.stapp ~= nil and #legacyAccepted.stapp == 9, '0.5.17 accepts 9-field STAPP')
        assert(legacyAccepted.droppedGuild == 1 and legacyAccepted.ignoredWhisper == 1,
            '0.5.17 drops STFAILVL and ignores STAPPILVL without blocking base data')
    ''')


def test_free_agent_outbound_relay_ilvl_order_and_fields():
    lua = make_env(player_name='Ретранслятор')
    lua.execute('''
        local S = OldKraken.GuildStatics
        local comm = OldKraken.Communication
        local G = OldKraken.GroupFinder
        local now = GetServerTime()

        comm.rosterPresence['Агент1-Forever'] = true
        comm.rosterVersions['Агент1-Forever'] = '0.5.18-alpha.1'

        local scheduledRelay = nil
        C_Timer = {
            After = function(_, fn)
                scheduledRelay = fn
            end
        }

        -- Seed an authoritative non-relayed Free Agent with ilvl = 52 at rev = 3
        S._applyIncomingFreeAgent('Агент1', G._pack({
            'Агент1', 'Агент1', 'MG', '60', '001', '1000000',
            '19:00', '23:00', 'progress', 'relay_note', '3', tostring(now), '1'
        }), false)
        S._applyIncomingFreeAgentIlvl('Агент1', G._pack({ 'Агент1', 'Агент1', '3', '52' }))

        local db = OldKraken.DB.statics.guilds['Forever\001Old Kraken']
        local fa = db.freeAgents['Агент1']
        assert(fa and not fa.relayed and fa.rev == 3 and fa.ilvl == 52,
            'precondition: authoritative FA with ilvl=52 stored')

        local sendLog = {}
        local origSend = comm.SendProtocol
        comm.SendProtocol = function(self, kind, payload, target)
            local ok, cid = origSend(self, kind, payload, target)
            sendLog[#sendLog + 1] = { kind = kind, payload = payload, target = target, ok = ok, cid = cid }
            return ok, cid
        end

        S._syncMyFreeAgents(now)
        assert(scheduledRelay ~= nil, 'relay timer callback must be scheduled')
        scheduledRelay()

        assert(#sendLog == 2, 'outbound relay must send STFARELAY followed by STFAILVL')
        assert(sendLog[1].kind == 'STFARELAY', 'first outbound call must be STFARELAY')
        assert(sendLog[2].kind == 'STFAILVL', 'second outbound call must be STFAILVL')
        assert(#comm.queue >= 2, 'comm.queue must contain queued frames for both messages')
        local seenSidecar = false
        local relayFrames, sidecarFrames = 0, 0
        for _, qentry in ipairs(comm.queue) do
            local qkind = qentry.job and qentry.job.kind
            if qkind == 'STFARELAY' then
                assert(not seenSidecar, 'STFARELAY frames must precede STFAILVL in comm.queue')
                relayFrames = relayFrames + 1
            elseif qkind == 'STFAILVL' then
                seenSidecar = true
                sidecarFrames = sidecarFrames + 1
            end
        end
        assert(relayFrames >= 1 and sidecarFrames >= 1,
            'comm.queue must contain both STFARELAY and STFAILVL frames in order')

        local baseFields = G._unpackFields(sendLog[1].payload, 20)
        assert(baseFields and #baseFields == 13, 'STFARELAY base payload must remain exactly 13 fields')
        assert(baseFields[1] == 'Агент1' and baseFields[2] == 'Агент1'
            and baseFields[11] == '3' and baseFields[13] == '1',
            'STFARELAY base payload must carry profile identity, rev, and active flag')

        local sideFields = G._unpackFields(sendLog[2].payload, 10)
        assert(sideFields and #sideFields == 4, 'STFAILVL sidecar must carry 4 fields')
        assert(sideFields[1] == 'Агент1' and sideFields[2] == 'Агент1'
            and sideFields[3] == '3' and sideFields[4] == '52',
            'STFAILVL sidecar must bind to exact name, owner, rev, and ilvl')

        -- If STFARELAY fails to enqueue, STFAILVL must not be sent
        comm.queue = {}
        sendLog = {}
        comm.SendProtocol = function(self, kind, payload, target)
            sendLog[#sendLog + 1] = { kind = kind }
            return false, 'queue full'
        end
        S._syncMyFreeAgents(now)
        assert(scheduledRelay ~= nil, 'relay timer callback must be scheduled on retry')
        scheduledRelay()
        assert(#sendLog == 1 and sendLog[1].kind == 'STFARELAY',
            'STFAILVL must not be sent if STFARELAY enqueue fails')

        -- If fa.ilvl is nil, STFARELAY is still sent (13 fields) without STFAILVL
        comm.SendProtocol = function(self, kind, payload, target)
            local ok, cid = origSend(self, kind, payload, target)
            sendLog[#sendLog + 1] = { kind = kind, payload = payload }
            return ok, cid
        end
        sendLog = {}
        fa.ilvl = nil
        S._syncMyFreeAgents(now)
        scheduledRelay()
        assert(#sendLog == 1 and sendLog[1].kind == 'STFARELAY',
            'without ilvl, relay sends only 13-field STFARELAY')
        local noIlvlFields = G._unpackFields(sendLog[1].payload, 20)
        assert(noIlvlFields and #noIlvlFields == 13, 'STFARELAY without ilvl must still be 13 fields')
    ''')


def test_free_agent_sidecar_before_base_drop_and_sync_recovery():
    sender_lua = make_env(player_name='Агент1')
    recv_lua = make_env(player_name='Гравець')

    sender_lua.execute('''
        function GetAverageItemLevel() return 54.0, 49.0, 54.0 end
        OldKraken.Communication.rosterPresence['Гравець-Forever'] = true
        OldKraken.Communication.rosterVersions['Гравець-Forever'] = '0.5.18-alpha.1'
    ''')
    recv_lua.execute('''
        OldKraken.Communication.rosterPresence['Агент1-Forever'] = true
        OldKraken.Communication.rosterVersions['Агент1-Forever'] = '0.5.18-alpha.1'
    ''')

    def drain_queue(src_lua):
        src_lua.execute('''
            local msgs = {}
            for _, job in ipairs(OldKraken.Communication.queue) do
                msgs[#msgs + 1] = { job.job and job.job.kind, job.message, job.channel or 'GUILD' }
            end
            OldKraken.Communication.queue = {}
            _G._DRAINED_MSGS = msgs
        ''')
        return list(src_lua.eval('_G._DRAINED_MSGS').values())

    def deliver_msgs(msgs, dst_lua, sender):
        for item in msgs:
            dst_lua.globals()._MSG = item[2]
            dst_lua.globals()._CHAN = item[3]
            dst_lua.globals()._SENDER = sender
            dst_lua.execute("OldKraken.Communication:OnAddonMessage('OLDKRKN', _MSG, _CHAN, _SENDER)")

    # Sender publishes Free Agent (queues STFA + STFAILVL)
    sender_lua.execute('''
        local fa, err = OldKraken.GuildStatics:PublishFreeAgent({
            roles = { 'D' },
            days = { 'Пн' },
            timeStart = '19:00',
            timeEnd = '23:00',
            style = 'progress',
            note = 'BeforeBase',
        })
        assert(fa ~= nil and fa.rev == 1 and fa.ilvl == 49, err or 'publish failed')
    ''')

    initial_msgs = drain_queue(sender_lua)
    stfa_msgs = [m for m in initial_msgs if m[1] == 'STFA']
    stfailvl_msgs = [m for m in initial_msgs if m[1] == 'STFAILVL']
    assert len(stfa_msgs) >= 1 and len(stfailvl_msgs) >= 1

    # 1. Deliver STFAILVL BEFORE base STFA: orphan sidecar must be safely dropped
    deliver_msgs(stfailvl_msgs, recv_lua, 'Агент1')
    recv_lua.execute('''
        local db = OldKraken.DB.statics.guilds['Forever\001Old Kraken']
        assert(db.freeAgents['Агент1'] == nil,
            'orphan STFAILVL before base STFA must not create a Free Agent profile')
    ''')

    # 2. Deliver base STFA afterwards: profile exists with nil ilvl
    deliver_msgs(stfa_msgs, recv_lua, 'Агент1')
    recv_lua.execute('''
        local db = OldKraken.DB.statics.guilds['Forever\001Old Kraken']
        local fa = db.freeAgents['Агент1']
        assert(fa ~= nil and fa.rev == 1 and fa.note == 'BeforeBase',
            'base STFA must create Free Agent profile')
        assert(fa.ilvl == nil,
            'base STFA without subsequent sidecar leaves ilvl nil')
    ''')

    # 3. Trigger existing sync mechanism (RequestSync -> STQ -> _syncMyFreeAgents -> STFA + STFAILVL)
    recv_lua.execute('''
        local ok = OldKraken.GuildStatics:RequestSync(true)
        assert(ok == true, 'RequestSync must queue STQ')
    ''')
    sync_query_msgs = drain_queue(recv_lua)
    assert len(sync_query_msgs) >= 1 and sync_query_msgs[0][1] == 'STQ'
    deliver_msgs(sync_query_msgs, sender_lua, 'Гравець')

    sync_reply_msgs = drain_queue(sender_lua)
    assert any(m[1] == 'STFA' for m in sync_reply_msgs) and any(m[1] == 'STFAILVL' for m in sync_reply_msgs), \
        'sender sync reply must re-emit STFA and STFAILVL'
    deliver_msgs(sync_reply_msgs, recv_lua, 'Агент1')

    recv_lua.execute('''
        local db = OldKraken.DB.statics.guilds['Forever\001Old Kraken']
        local fa = db.freeAgents['Агент1']
        assert(fa ~= nil and fa.rev == 1 and fa.note == 'BeforeBase',
            'sync recovery must preserve exact Free Agent profile without duplication')
        assert(fa.ilvl == 49,
            'existing sync mechanism must recover ilvl=49 after sidecar-before-base drop')
    ''')


if __name__ == '__main__':
    test_armory_slug_and_utf8_lower()
    test_worst_case_40_member_serialization()
    test_whisper_fail_closed_and_self_app_local()
    test_sentby_applicant_and_whisper_dropped()
    test_tombstone_and_owner_auth_and_announce()
    test_tombstone_sync_ttl_and_prune()
    test_remove_roster_member_clears_inbox_and_marks_removed()
    test_full_roster_reserve_accept_preserves_needs_and_not_marked_removed()
    test_delete_static_clears_my_apps_and_dismiss_non_pending()
    test_mass_invite_rl_guard_and_filtering()
    test_mass_invite_solo_cap_conversion_and_raid_continuation()
    test_mass_invite_convert_cooldown_combat_and_permissions()
    test_mass_invite_raid_cap_40_and_expiry()
    test_mass_invite_small_queue_finishes_without_raid_convert()
    test_mass_invite_single_failure_continues_and_caches_roster()
    test_free_agents_relay_and_tombstone_protection()
    test_free_agents_alt_ownership_and_publish_guard()
    test_free_agents_invite_security_idempotency_drop_and_throttle()
    test_free_agents_invite_30s_throttle_first_send_and_drop()
    test_free_agents_english_localization()
    test_free_agents_direct_stfa_spoofing_and_tombstone_ownership()
    test_reserve_beyond_40_main_caps_and_transitions()
    test_legacy_payload_276_and_decoder_limits()
    test_writer_validation_and_precommit_atomicity()
    test_legacy_rl_40_cap_compatibility()
    test_item_level_free_agents_and_applications()
    test_item_level_sidecar_compatibility_and_security()
    test_free_agent_outbound_relay_ilvl_order_and_fields()
    test_free_agent_sidecar_before_base_drop_and_sync_recovery()
    print('Guild Statics checks passed')
