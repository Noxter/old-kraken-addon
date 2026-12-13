import re
from pathlib import Path
from lupa.lua51 import LuaRuntime

ROOT = Path(__file__).resolve().parents[1]


def make_env(player_name='Лидер', local_version='0.5.15', guild_ranks=None, server_time=1700000000, isolate_policy=True):
    lua = LuaRuntime(unpack_returned_tuples=True)
    ranks = guild_ranks or {
        'Лидер': 0,
        'Офіцер': 1,
        'Гравець': 2,
        'Alice': 2,
        'Bob': 2,
        'Carol': 2,
        'Peer': 2,
        'OldPeer': 2,
    }
    ranks_lua = '{ ' + ', '.join(f'[{k!r}] = {v}' for k, v in ranks.items()) + ' }'
    lua.execute(f'''
        local now = {server_time}
        local sentChat = {{}}
        local sentAddon = {{}}
        local invited = {{}}
        local guildRanks = {ranks_lua}
        function GetTime() return now end
        function GetServerTime() return now end
        function AdvanceTime(sec) now = now + sec end
        function GetRealmName() return 'Forever' end
        function GetGuildInfo(unit) return 'Old Kraken' end
        function IsInGuild() return true end
        function UnitName(unit) return {player_name!r}, nil end
        function GetNormalizedRealmName() return 'Forever' end
        function GetCVar() return 'Forever' end
        function GetAddOnMetadata(addon, field)
            if field == 'Version' then return {local_version!r} end
            return nil
        end
        function GetNumGuildMembers()
            local n = 0
            for _ in pairs(guildRanks) do n = n + 1 end
            return n
        end
        function GetGuildRosterInfo(idx)
            local i = 0
            for name, rank in pairs(guildRanks) do
                i = i + 1
                if i == idx then
                    return name, 'Rank' .. rank, rank, 60, 'Warrior', 'Orgrimmar', '', '', true
                end
            end
        end
        function SetGuildMemberRank(name, rank)
            guildRanks[name] = rank
        end
        function SendChatMessage(msg, ch) sentChat[#sentChat + 1] = {{ msg = msg, ch = ch }} end
        function GetSentChat() return sentChat end
        function ClearSentChat() sentChat = {{}} end
        function InviteUnit(name) invited[#invited + 1] = name; return true end
        function GetInvited() return invited end
        function ClearInvited() invited = {{}} end
        function GetNumGroupMembers() return 0 end
        function IsInRaid() return false end
        function UnitInRaid() return false end
        function UnitInParty() return false end
        function InCombatLockdown() return false end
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
            version = {local_version!r},
            name = 'OldKraken',
            _events = {{}},
            On = function(self, name, fn)
                self._events[name] = self._events[name] or {{}}
                table.insert(self._events[name], fn)
            end,
            Fire = function(self, name, ...)
                for _, fn in ipairs(self._events[name] or {{}}) do
                    fn(...)
                end
            end,
            Print = function() end,
            PrintError = function() end,
        }}
    ''')

    for fname in ('Database.lua', 'Locale.lua', 'Communication.lua', 'GroupFinder.lua', 'GuildStatics.lua'):
        lua.execute((ROOT / fname).read_text(encoding='utf-8'))

    if isolate_policy:
        lua.execute('''
            local comm = OldKraken.Communication
            comm.COMPATIBILITY_GATE_ENABLED = false
            comm.GATE_RECEIVER_ENABLED = true
            comm.GATE_PUBLISHER_ENABLED = false
            comm.MIN_SUPPORTED_VERSION = nil
            local S = OldKraken.GuildStatics
            S.PROTOCOL_ENFORCEMENT_ENABLED = false
            S.MIN_PROTOCOL_VERSION = nil
            S.USE_GLOBAL_GATE_FLOOR = false
        ''')

    lua.execute('''
        OldKraken.Database:Initialize()
        OldKraken.Communication.ready = true
        OldKraken:Fire('INITIALIZED')
    ''')
    return lua


def deliver_queue(src_lua, dst_lua, sender):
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


def inject_protocol(dst_lua, kind, payload_lua_expr, sender, channel='GUILD'):
    dst_lua.globals()._INJ_KIND = kind
    dst_lua.globals()._INJ_SENDER = sender
    dst_lua.globals()._INJ_CHAN = channel
    dst_lua.execute(f'''
        local payload = {payload_lua_expr}
        local comm = OldKraken.Communication
        local partSize = 80
        local total = math.max(1, math.ceil(#payload / partSize))
        local id = '1700000000-123456-' .. tostring(math.random(100, 999))
        for part = 1, total do
            local chunk = payload:sub((part - 1) * partSize + 1, part * partSize)
            local hex = chunk:gsub('.', function(ch) return string.format('%02X', string.byte(ch)) end)
            local frame = string.format('GF2^%s^%s^%d^%d^%s', _INJ_KIND, id, part, total, hex)
            comm:OnAddonMessage('OLDKRKN', frame, _INJ_CHAN, _INJ_SENDER)
        end
    ''')



def test_release_policy_configuration_and_effective_floor():
    toc = (ROOT / 'OldKraken.toc').read_text(encoding='utf-8')
    match = re.search(r'^## Version:\\s*(\\S+)\\s*
    src = (ROOT / 'GuildStatics.lua').read_text(encoding='utf-8')
    matches = re.findall(r'^function\s+Statics:SetRosterMemberReserve\s*\(', src, flags=re.MULTILINE)
    assert len(matches) == 1, f'Expected exactly 1 SetRosterMemberReserve definition, found {len(matches)}'


def test_wire_encode_decode_legacy_and_malformed():
    lua = make_env('Лидер')
    lua.execute('''
        local S = OldKraken.GuildStatics
        local C = OldKraken.GroupFinder

        -- Modern round-trip with reserve and main members
        local s = {
            id = 'st1', name = 'Raid One', rl = 'Лидер', size = 10, style = 'progress',
            loot = 'MS > OS', days = { 'Ср', 'Нд' }, timeStart = '20:00', timeEnd = '23:00',
            open = true, needs = { T = 1, H = 1, D = 2 }, desc = 'Test',
            rev = 3, updatedAt = 1700000000,
            roster = {
                { name = 'Лидер', classFile = 'WARRIOR', role = 'T', reserve = nil },
                { name = 'Гравець', classFile = 'MAGE', role = 'D', reserve = true },
            },
        }
        local payload = S._encodeStatic(s)
        assert(type(payload) == 'string' and #payload <= 2560)
        local dec, isLegacy = S._decodeStatic(payload)
        assert(dec ~= nil and isLegacy == false)
        assert(dec.roster[1].reserve == nil)
        assert(dec.roster[2].reserve == true)

        -- Empty roster modern payload (18 fields, empty reserveBits)
        local emptyStatic = {
            id = 'st0', name = 'Empty', rl = 'Лидер', size = 10, style = 'casual',
            loot = 'SR', days = { 'Пн' }, timeStart = '19:00', timeEnd = '22:00',
            open = true, needs = { T = 2, H = 2, D = 6 }, desc = '',
            rev = 1, updatedAt = 1700000000, roster = {},
        }
        local p0 = S._encodeStatic(emptyStatic)
        local d0, leg0 = S._decodeStatic(p0)
        assert(d0 ~= nil and leg0 == false and #d0.roster == 0)

        -- Legacy 17 + 3*N payload detection
        local legacyFields = {
            'st1', 'Raid One', 'Лидер', '10', 'progress', 'MS > OS', '0010001',
            '20:00', '23:00', '1', '1', '1', '2', 'Test', '4', '1700000010', '2',
            'Лидер', 'WR', 'T',
            'Гравець', 'MG', 'D',
        }
        local legacyPayload = C._pack(legacyFields)
        local dLeg, flagLeg = S._decodeStatic(legacyPayload)
        assert(dLeg ~= nil and flagLeg == true)
        assert(dLeg.roster[1].reserve == nil and dLeg.roster[2].reserve == nil)

        -- Malformed reserveBits (wrong length)
        local badLenFields = {}
        for i = 1, #legacyFields do badLenFields[i] = legacyFields[i] end
        badLenFields[#badLenFields + 1] = '0'
        assert(S._decodeStatic(C._pack(badLenFields)) == nil, 'Wrong reserveBits length must fail')

        -- Malformed reserveBits (invalid character)
        local badCharFields = {}
        for i = 1, #legacyFields do badCharFields[i] = legacyFields[i] end
        badCharFields[#badCharFields + 1] = '02'
        assert(S._decodeStatic(C._pack(badCharFields)) == nil, 'Invalid reserveBits char must fail')

        -- Truncated payload
        local truncFields = {}
        for i = 1, #legacyFields - 1 do truncFields[i] = legacyFields[i] end
        assert(S._decodeStatic(C._pack(truncFields)) == nil, 'Truncated payload must fail')

        -- Oversized payload (> 2560 B)
        local huge = {
            id = 'stbig', name = string.rep('A', 60), rl = 'Лидер', size = 40, style = 'progress',
            loot = string.rep('L', 32), days = { 'Ср' }, timeStart = '20:00', timeEnd = '23:00',
            open = true, needs = { T = 1, H = 1, D = 1 }, desc = string.rep('D', 180),
            rev = 1, updatedAt = 1700000000, roster = {},
        }
        for i = 1, 40 do
            huge.roster[i] = { name = string.rep('N', 60) .. tostring(i), classFile = 'WARRIOR', role = 'D', reserve = true }
        end
        assert(S._encodeStatic(huge) == nil, 'Oversized payload > 2560 B must return nil')
    ''')


def test_reserve_persistence_legacy_protection_and_rl_recovery():
    rl = make_env('Лидер')
    peer = make_env('Peer')

    rl.execute('''
        local S = OldKraken.GuildStatics
        local s, err = S:SaveStatic({
            name = 'Karazhan 10', size = 10, style = 'progress', loot = 'MS > OS',
            days = { 'Ср' }, timeStart = '20:00', timeEnd = '23:00', open = true,
            needs = { T = 1, H = 2, D = 5 },
            roster = {
                { name = 'Лидер', classFile = 'WARRIOR', role = 'T' },
                { name = 'Гравець', classFile = 'MAGE', role = 'D', reserve = true },
            },
        })
        assert(s ~= nil, err)
        _G._SID = s.id

        -- Edit static: must preserve reserve flag
        local edited = S:SaveStatic({
            id = s.id, name = 'Karazhan 10 Updated', size = 10, style = 'progress', loot = 'MS > OS',
            days = { 'Ср' }, timeStart = '20:00', timeEnd = '23:00', open = true,
            needs = { T = 1, H = 2, D = 5 },
        })
        assert(edited ~= nil)
        assert(S:IsReserveMember(s.id, 'Гравець') == true)
        local mainC, resC, totC = S:GetRosterCounts(s.id)
        assert(mainC == 1 and resC == 1 and totC == 2)
    ''')
    sid = rl.eval('_G._SID')
    deliver_queue(rl, peer, 'Лидер')

    # Legacy 17+3*N STUPD from RL must NOT erase known reserve on peer
    inject_protocol(
        peer,
        'STUPD',
        f"OldKraken.GroupFinder._pack({{ {sid!r}, 'Karazhan 10 Legacy', 'Лидер', '10', 'progress', 'MS > OS', '0010000', '20:00', '23:00', '1', '1', '2', '5', 'Legacy desc', '9', '1700000100', '2', 'Лидер', 'WR', 'T', 'Гравець', 'MG', 'D' }})",
        'Лидер',
    )
    peer.execute(f'''
        local S = OldKraken.GuildStatics
        assert(S:IsReserveMember({sid!r}, 'Гравець') == true, 'Legacy payload must NOT erase known reserve')
    ''')

    # RL loses local DB (simulated reload wipe) and recovers via peer STRELAY with reserve intact
    rl.execute(f'''
        OldKraken.DB.statics.guilds['Forever\\001Old Kraken'].items = {{}}
        OldKraken.DB.statics.guilds['Forever\\001Old Kraken'].tombstones = {{}}
        assert(OldKraken.GuildStatics:GetStatic({sid!r}) == nil)
    ''')
    peer.execute(f'''
        local S = OldKraken.GuildStatics
        local s = S:GetStatic({sid!r})
        assert(s ~= nil)
        local p = S._encodeStatic(s)
        OldKraken.Communication:SendProtocol('STRELAY', p)
    ''')
    deliver_queue(peer, rl, 'Peer')
    rl.execute(f'''
        local S = OldKraken.GuildStatics
        local recovered = S:GetStatic({sid!r})
        assert(recovered ~= nil and not recovered.relayed, 'Original RL must recover authoritative static')
        assert(S:IsReserveMember({sid!r}, 'Гравець') == true, 'Recovery must preserve reserve state')
    ''')


def test_rl_only_movement_accounting_and_invite_exclusion():
    rl = make_env('Лидер')
    peer = make_env('Гравець')

    rl.execute('''
        local S = OldKraken.GuildStatics
        local s = S:SaveStatic({
            name = 'ZulGurub 10', size = 10, style = 'casual', loot = 'MS > OS',
            days = { 'Пт' }, timeStart = '20:00', timeEnd = '23:00', open = true,
            needs = { T = 0, H = 1, D = 2 },
            roster = {
                { name = 'Лидер', classFile = 'WARRIOR', role = 'T' },
                { name = 'Гравець', classFile = 'MAGE', role = 'D' },
                { name = 'Alice', classFile = 'PRIEST', role = 'H', reserve = true },
            },
        })
        assert(s ~= nil)
        _G._SID = s.id

        -- InviteAll must exclude Alice (reserve) and include Гравець (main)
        assert(S:HasInvitableMembers(s.id) == true)
        local invList = S:GetInvitableMembers(s.id)
        assert(#invList == 1 and invList[1] == 'Гравець')
        assert(S:InviteAll(s.id) == true)
        local invited = GetInvited()
        assert(#invited == 1 and invited[1] == 'Гравець')

        -- Move Гравець to reserve -> InviteAll has no invitable main members
        ClearInvited()
        assert(S:SetRosterMemberReserve(s.id, 'Гравець', true) == true)
        assert(S:IsReserveMember(s.id, 'Гравець') == true)
        assert(S:HasInvitableMembers(s.id) == false)
        assert(S:InviteAll(s.id) == false)

        -- Move Alice to main -> succeeds since mainCount=1 < size=10
        assert(S:SetRosterMemberReserve(s.id, 'Alice', false) == true)
        assert(S:IsReserveMember(s.id, 'Alice') == false)
        local inv2 = S:GetInvitableMembers(s.id)
        assert(#inv2 == 1 and inv2[1] == 'Alice')
    ''')
    sid = rl.eval('_G._SID')
    deliver_queue(rl, peer, 'Лидер')

    # Non-RL cannot mutate reserve
    peer.execute(f'''
        local ok, err = OldKraken.GuildStatics:SetRosterMemberReserve({sid!r}, 'Alice', true)
        assert(ok == false and err == 'forbidden')
    ''')

    # Application acceptance into reserve vs main, and main_full guard
    rl.execute('''
        local S = OldKraken.GuildStatics
        local roster = {}
        for i = 1, 10 do
            roster[i] = { name = 'Main' .. i, classFile = 'WARRIOR', role = 'D' }
        end
        roster[11] = { name = 'Bench1', classFile = 'MAGE', role = 'D', reserve = true }
        local s = S:SaveStatic({
            name = 'Full10', size = 10, style = 'progress', loot = 'MS > OS',
            days = { 'Сб' }, timeStart = '20:00', timeEnd = '23:00', open = true,
            needs = { T = 0, H = 0, D = 2 },
            roster = roster,
        })
        assert(s ~= nil)
        -- Promoting Bench1 to main when mainCount==10 must fail with main_full
        local ok, err = S:SetRosterMemberReserve(s.id, 'Bench1', false)
        assert(ok == false and err == 'main_full')

        -- AnnounceStatic uses mainCount (10 >= 10) -> "набір у резерв"
        ClearSentChat()
        assert(S:AnnounceStatic(s.id) == true)
        local chat = GetSentChat()
        assert(#chat == 1 and chat[1].msg:find('набір у резерв', 1, true) ~= nil)

        -- Accepting a full-attendance applicant when main is full adds them as reserve without decrementing needs
        local okApp = S:SubmitApplication(s.id, {
            applicant = 'LateJoiner', classFile = 'PRIEST', level = 60, role = 'D', attendance = 'full', note = ''
        })
        assert(okApp == true)
        local inbox = S:GetInboxForStatic(s.id)
        assert(#inbox == 1)
        assert(S:DecideApplication(inbox[1].id, 'accepted') == true)
        assert(S:IsReserveMember(s.id, 'LateJoiner') == true)
        local updated = S:GetStatic(s.id)
        assert(updated.needs.D == 2, 'Needs must not decrement when placed in reserve')
    ''')


def test_stdel_round6_and_untrusted_relay():
    rl = make_env('Лидер')
    victim = make_env('Гравець')

    rl.execute('''
        local S = OldKraken.GuildStatics
        local s = S:SaveStatic({
            name = 'ToDelete', size = 10, style = 'progress', loot = 'MS > OS',
            days = { 'Ср' }, timeStart = '20:00', timeEnd = '23:00', open = true,
            needs = { T = 1, H = 1, D = 2 },
            roster = { { name = 'Лидер', classFile = 'WARRIOR', role = 'T' } },
        })
        _G._SID = s.id
    ''')
    sid = rl.eval('_G._SID')
    deliver_queue(rl, victim, 'Лидер')

    # Equal/older STDEL on authoritative static must be rejected
    inject_protocol(victim, 'STDEL', f"OldKraken.GroupFinder._pack({{ {sid!r}, 'Лидер', '1', '1700000050' }})", 'Лидер')
    victim.execute(f'''
        local S = OldKraken.GuildStatics
        assert(S:GetStatic({sid!r}) ~= nil, 'Equal-rev STDEL must not delete authoritative static')
    ''')

    # Untrusted relay with inflated rev=999 cannot veto RL-origin STDEL rev=2
    victim2 = make_env('Alice')
    inject_protocol(
        victim2,
        'STRELAY',
        f"OldKraken.GuildStatics._encodeStatic({{ id = {sid!r}, name = 'ToDelete', rl = 'Лидер', size = 10, style = 'progress', loot = 'MS > OS', days = {{ 'Ср' }}, timeStart = '20:00', timeEnd = '23:00', open = true, needs = {{ T = 1, H = 1, D = 2 }}, desc = '', rev = 999, updatedAt = 1700000010, roster = {{ {{ name = 'Лидер', classFile = 'WARRIOR', role = 'T' }} }} }})",
        'Peer',
    )
    victim2.execute(f'''
        local S = OldKraken.GuildStatics
        assert(S:GetStatic({sid!r}) ~= nil and S:GetStatic({sid!r}).relayed == true)
    ''')
    inject_protocol(victim2, 'STDEL', f"OldKraken.GroupFinder._pack({{ {sid!r}, 'Лидер', '2', '1700000060' }})", 'Лидер')
    victim2.execute(f'''
        assert(OldKraken.GuildStatics:GetStatic({sid!r}) == nil, 'Untrusted relay rev=999 must not veto RL STDEL rev=2')
    ''')


def test_gate_and_protocol_ingress_separation_and_unknown_sender_r2():
    # 1. Isolated unit-test baseline; actual alpha/release defaults are checked separately.
    lua = make_env('Лидер', local_version='0.5.15')
    lua.execute('''
        local comm = OldKraken.Communication
        local S = OldKraken.GuildStatics
        assert(comm.COMPATIBILITY_GATE_ENABLED == false)
        assert(comm.GATE_PUBLISHER_ENABLED == false)
        assert(comm.MIN_SUPPORTED_VERSION == nil)
        assert(S.PROTOCOL_ENFORCEMENT_ENABLED == false)
        assert(S.MIN_PROTOCOL_VERSION == nil)
        assert(S:GetEffectiveMinProtocolVersion() == nil)
    ''')

    # 2. Publisher lifecycle (authorized officer/GM publishes OKP^GATE^ when enabled; non-officer cannot)
    pub = make_env('Лидер', local_version='0.5.15')
    pub.execute('''
        local comm = OldKraken.Communication
        comm.COMPATIBILITY_GATE_ENABLED = true
        comm.GATE_PUBLISHER_ENABLED = true
        comm.MIN_SUPPORTED_VERSION = '0.5.14'
        assert(comm:PublishCompatibilityGate(true) == true)
    ''')
    old_client = make_env('Гравець', local_version='0.5.13')
    old_client.execute('''
        OldKraken.Communication.COMPATIBILITY_GATE_ENABLED = true
        OldKraken.Communication:RecordRosterPresence('Лидер', '0.5.15')
    ''')
    deliver_queue(pub, old_client, 'Лидер')
    old_client.execute('''
        local state = OldKraken.Communication:GetCompatibilityGateState()
        assert(state.blocked == true and state.minVersion == '0.5.14')
        -- UI Gate alone does NOT enforce static protocol ingress
        assert(OldKraken.GuildStatics.PROTOCOL_ENFORCEMENT_ENABLED == false)
    ''')

    # 3. Independent protocol ingress enforcement (tested for both 0.5.14 and 0.5.15 floors)
    for floor_ver in ('0.5.14', '0.5.15'):
        rx = make_env('Лидер', local_version='0.5.15')
        rx.execute(f'''
            local comm = OldKraken.Communication
            local S = OldKraken.GuildStatics
            local C = OldKraken.GroupFinder
            -- UI Gate remains OFF while protocol enforcement is ON
            assert(comm.COMPATIBILITY_GATE_ENABLED == false)
            S.PROTOCOL_ENFORCEMENT_ENABLED = true
            S.MIN_PROTOCOL_VERSION = {floor_ver!r}

            local oldSender = ({floor_ver!r} == '0.5.14') and '0.5.13' or '0.5.14'
            comm:RecordRosterPresence('OldPeer', oldSender)
            comm:RecordRosterPresence('Peer', {floor_ver!r})

            local seq = 0
            local function sendStaticKind(kind, sender, id, rev)
                seq = seq + 1
                local st = {{
                    id = id, name = 'Test ' .. id, rl = (kind == 'STRELAY') and 'Peer' or sender,
                    size = 10, style = 'progress', loot = 'MS > OS',
                    days = {{ 'Ср' }}, timeStart = '20:00', timeEnd = '23:00',
                    open = true, needs = {{ T = 1, H = 1, D = 2 }}, desc = '',
                    rev = rev, updatedAt = 1700000000,
                    roster = {{ {{ name = sender, classFile = 'WARRIOR', role = 'T' }} }},
                }}
                local p = S._encodeStatic(st)
                local total = math.max(1, math.ceil(#p / 80))
                local msgId = '1700000000-123456-' .. tostring(seq)
                for part = 1, total do
                    local chunk = p:sub((part - 1) * 80 + 1, part * 80)
                    local hex = chunk:gsub('.', function(ch) return string.format('%02X', string.byte(ch)) end)
                    comm:OnAddonMessage('OLDKRKN', string.format('GF2^%s^%s^%d^%d^%s', kind, msgId, part, total, hex), 'GUILD', sender)
                end
            end

            -- Reject known-old sender on STNEW, STUPD, STSYNC, STRELAY
            for _, kind in ipairs({{ 'STNEW', 'STUPD', 'STSYNC', 'STRELAY' }}) do
                sendStaticKind(kind, 'OldPeer', 'old_' .. kind, 1)
                assert(S:GetStatic('old_' .. kind) == nil, kind .. ' from known-old sender must be rejected')
            end

            -- Accept floor-compliant sender for STNEW, then reject STDEL from OldPeer
            sendStaticKind('STNEW', 'Peer', 'valid1', 1)
            assert(S:GetStatic('valid1') ~= nil)
            local delP = C._pack({{ 'valid1', 'Peer', '2', '1700000050' }})
            local dmsg = 'GF2^STDEL^del1^1^1^' .. delP:gsub('.', function(ch) return string.format('%02X', string.byte(ch)) end)
            comm:OnAddonMessage('OLDKRKN', dmsg, 'GUILD', 'OldPeer')
            assert(S:GetStatic('valid1') ~= nil, 'STDEL from known-old sender must be rejected')

            -- STAPP remains outside static snapshot ingress gate
            local appP = C._pack({{ 'ap1', 'valid1', 'OldPeer', 'WARRIOR', '60', 'T', 'full', '', '1700000010' }})
            local amsg = 'GF2^STAPP^ap1^1^1^' .. appP:gsub('.', function(ch) return string.format('%02X', string.byte(ch)) end)
            -- Make Лидер the RL of valid2 so inboxApps can receive STAPP from OldPeer
            local s2 = S:SaveStatic({{
                name = 'OwnStatic', size = 10, style = 'progress', loot = 'MS > OS',
                days = {{ 'Ср' }}, timeStart = '20:00', timeEnd = '23:00', open = true,
                needs = {{ T = 1, H = 1, D = 2 }},
                roster = {{ {{ name = 'Лидер', classFile = 'WARRIOR', role = 'T' }} }},
            }})
            local appP2 = C._pack({{ 'ap2', s2.id, 'OldPeer', 'WARRIOR', '60', 'T', 'full', '', '1700000010' }})
            local amsg2 = 'GF2^STAPP^1700000000-123456-99^1^1^' .. appP2:gsub('.', function(ch) return string.format('%02X', string.byte(ch)) end)
            comm:OnAddonMessage('OLDKRKN', amsg2, 'WHISPER', 'OldPeer')
            assert(#S:GetInboxForStatic(s2.id) == 1, 'STAPP must remain outside static snapshot ingress gate')
        ''')

    # 4. All 5 r2 unknown-sender recovery retry scenarios
    # Scenario 1: Unrelated sender event does not clear tracked sender or call RequestSync
    u1 = make_env('Лидер', local_version='0.5.15')
    u1.execute('''
        local comm = OldKraken.Communication
        local S = OldKraken.GuildStatics
        S.PROTOCOL_ENFORCEMENT_ENABLED = true
        S.MIN_PROTOCOL_VERSION = '0.5.15'
    ''')
    inject_protocol(u1, 'STUPD', "OldKraken.GuildStatics._encodeStatic({ id = 'u1', name = 'Unknown1', rl = 'Alice', size = 10, style = 'progress', loot = 'MS > OS', days = { 'Ср' }, timeStart = '20:00', timeEnd = '23:00', open = true, needs = { T = 1, H = 1, D = 2 }, desc = '', rev = 1, updatedAt = 1700000000, roster = { { name = 'Alice', classFile = 'WARRIOR', role = 'T' } } })", 'Alice')
    u1.execute('''
        local comm = OldKraken.Communication
        local S = OldKraken.GuildStatics
        assert(S:GetStatic('u1') == nil, 'Unknown sender must fail closed')
        local pending = S._GetPendingUnknownSyncSenders()
        assert(pending['Alice'] == true)

        comm.queue = {}
        -- Unrelated sender Bob resolves; Alice is still unknown
        comm:OnAddonMessage('OLDKRKN', 'OKP^HERE^0.5.15', 'GUILD', 'Bob')
        assert(pending['Alice'] == true, 'Unrelated roster event must not clear Alice')
        assert(#comm.queue == 0, 'Unrelated roster event must not queue STQ')
    ''')

    # Scenario 2: Active 30-second throttle keeps resolved sender pending until throttle clears
    u2 = make_env('Лидер', local_version='0.5.15')
    u2.execute('''
        local comm = OldKraken.Communication
        local S = OldKraken.GuildStatics
        S.PROTOCOL_ENFORCEMENT_ENABLED = true
        S.MIN_PROTOCOL_VERSION = '0.5.15'
        assert(S:RequestSync(true) == true)
        comm.queue = {}
    ''')
    inject_protocol(u2, 'STUPD', "OldKraken.GuildStatics._encodeStatic({ id = 'u2', name = 'Unknown2', rl = 'Alice', size = 10, style = 'progress', loot = 'MS > OS', days = { 'Ср' }, timeStart = '20:00', timeEnd = '23:00', open = true, needs = { T = 1, H = 1, D = 2 }, desc = '', rev = 1, updatedAt = 1700000000, roster = { { name = 'Alice', classFile = 'WARRIOR', role = 'T' } } })", 'Alice')
    u2.execute('''
        local comm = OldKraken.Communication
        local S = OldKraken.GuildStatics
        local pending = S._GetPendingUnknownSyncSenders()
        assert(pending['Alice'] == true)

        -- Alice resolves while 30s throttle is active
        comm.queue = {}
        comm:OnAddonMessage('OLDKRKN', 'OKP^HERE^0.5.15', 'GUILD', 'Alice')
        assert(pending['Alice'] == true, 'Resolved sender must stay pending when throttled')
        assert(#comm.queue == 0)

        -- Advance past 30s throttle and trigger ROSTER_ADDON_CHANGED
        AdvanceTime(31)
        OldKraken:Fire('ROSTER_ADDON_CHANGED')
        assert(pending['Alice'] == nil, 'Resolved sender must clear after STQ succeeds')
        assert(#comm.queue == 1 and comm.queue[1].message:find('GF2^STQ^', 1, true) == 1)
    ''')

    # Scenario 3: Queue length > 8 keeps resolved sender pending until queue drains <= 8
    u3 = make_env('Лидер', local_version='0.5.15')
    u3.execute('''
        local comm = OldKraken.Communication
        local S = OldKraken.GuildStatics
        S.PROTOCOL_ENFORCEMENT_ENABLED = true
        S.MIN_PROTOCOL_VERSION = '0.5.15'
    ''')
    inject_protocol(u3, 'STUPD', "OldKraken.GuildStatics._encodeStatic({ id = 'u3', name = 'Unknown3', rl = 'Alice', size = 10, style = 'progress', loot = 'MS > OS', days = { 'Ср' }, timeStart = '20:00', timeEnd = '23:00', open = true, needs = { T = 1, H = 1, D = 2 }, desc = '', rev = 1, updatedAt = 1700000000, roster = { { name = 'Alice', classFile = 'WARRIOR', role = 'T' } } })", 'Alice')
    u3.execute('''
        local comm = OldKraken.Communication
        local S = OldKraken.GuildStatics
        local pending = S._GetPendingUnknownSyncSenders()

        -- Fill queue above 8
        comm.queue = {}
        for i = 1, 9 do comm.queue[i] = { kind = 'DUMMY' } end
        comm:OnAddonMessage('OLDKRKN', 'OKP^HERE^0.5.15', 'GUILD', 'Alice')
        assert(pending['Alice'] == true, 'Resolved sender must stay pending when queue > 8')
        assert(#comm.queue == 9)

        -- Drain queue <= 8 and fire ROSTER_ADDON_CHANGED
        comm.queue = {}
        OldKraken:Fire('ROSTER_ADDON_CHANGED')
        assert(pending['Alice'] == nil, 'Resolved sender must clear once queue <= 8 allows STQ')
        assert(#comm.queue == 1 and comm.queue[1].message:find('GF2^STQ^', 1, true) == 1)
    ''')

    # Scenario 4: Multiple pending senders (Alice resolves, Carol stays nil)
    u4 = make_env('Лидер', local_version='0.5.15')
    u4.execute('''
        local S = OldKraken.GuildStatics
        S.PROTOCOL_ENFORCEMENT_ENABLED = true
        S.MIN_PROTOCOL_VERSION = '0.5.15'
    ''')
    for sender_name in ('Alice', 'Carol'):
        inject_protocol(
            u4,
            'STUPD',
            f"OldKraken.GuildStatics._encodeStatic({{ id = 'm_{sender_name}', name = 'S {sender_name}', rl = {sender_name!r}, size = 10, style = 'progress', loot = 'MS > OS', days = {{ 'Ср' }}, timeStart = '20:00', timeEnd = '23:00', open = true, needs = {{ T = 1, H = 1, D = 2 }}, desc = '', rev = 1, updatedAt = 1700000000, roster = {{ {{ name = {sender_name!r}, classFile = 'WARRIOR', role = 'T' }} }} }})",
            sender_name,
        )
    u4.execute('''
        local comm = OldKraken.Communication
        local S = OldKraken.GuildStatics
        local pending = S._GetPendingUnknownSyncSenders()
        assert(pending['Alice'] == true and pending['Carol'] == true)

        comm.queue = {}
        comm:OnAddonMessage('OLDKRKN', 'OKP^HERE^0.5.15', 'GUILD', 'Alice')
        assert(pending['Alice'] == nil, 'Alice resolved and STQ queued -> Alice cleared')
        assert(pending['Carol'] == true, 'Carol still unknown -> Carol remains pending')
        assert(#comm.queue == 1 and comm.queue[1].message:find('GF2^STQ^', 1, true) == 1)
    ''')

    # Scenario 5: One-shot STUPD -> presence resolution -> STQ -> STSYNC recovery sequence
    sender = make_env('Alice', local_version='0.5.15')
    receiver = make_env('Лидер', local_version='0.5.15')
    receiver.execute('''
        OldKraken.GuildStatics.PROTOCOL_ENFORCEMENT_ENABLED = true
        OldKraken.GuildStatics.MIN_PROTOCOL_VERSION = '0.5.15'
    ''')
    sender.execute('''
        local s = OldKraken.GuildStatics:SaveStatic({
            name = 'Recovery Raid', size = 10, style = 'progress', loot = 'MS > OS',
            days = { 'Ср' }, timeStart = '20:00', timeEnd = '23:00', open = true,
            needs = { T = 1, H = 1, D = 2 },
            roster = {
                { name = 'Alice', classFile = 'WARRIOR', role = 'T' },
                { name = 'Гравець', classFile = 'MAGE', role = 'D', reserve = true },
            },
        })
        _G._SID = s.id
    ''')
    sid = sender.eval('_G._SID')
    # Receiver gets STNEW before Alice's version is known -> rejected + OKP^QUERY queued
    deliver_queue(sender, receiver, 'Alice')
    receiver.execute(f'''
        assert(OldKraken.GuildStatics:GetStatic({sid!r}) == nil)
        assert(OldKraken.GuildStatics._GetPendingUnknownSyncSenders()['Alice'] == true)
    ''')
    # Deliver receiver's OKP^QUERY to sender -> sender queues OKP^HERE^0.5.15
    deliver_queue(receiver, sender, 'Лидер')
    # Deliver sender's OKP^HERE^0.5.15 to receiver -> triggers STQ
    deliver_queue(sender, receiver, 'Alice')
    # Deliver receiver's STQ to sender -> sender queues STSYNC
    deliver_queue(receiver, sender, 'Лидер')
    # Deliver sender's STSYNC to receiver -> receiver now knows Alice is 0.5.15 and accepts STSYNC!
    deliver_queue(sender, receiver, 'Alice')
    receiver.execute(f'''
        local S = OldKraken.GuildStatics
        local rec = S:GetStatic({sid!r})
        assert(rec ~= nil, 'STSYNC must be accepted after presence resolution')
        assert(S:IsReserveMember({sid!r}, 'Гравець') == true)
        assert(S._GetPendingUnknownSyncSenders()['Alice'] == nil)
    ''')


def test_reserve_toggle_role_needs_accounting_r3():
    rl = make_env('Лидер')
    peer = make_env('Гравець')

    rl.execute('''
        local S = OldKraken.GuildStatics
        local s = S:SaveStatic({
            name = 'Needs Accounting 10', size = 10, style = 'progress', loot = 'MS > OS',
            days = { 'Ср' }, timeStart = '20:00', timeEnd = '23:00', open = true,
            needs = { T = 0, H = 1, D = 2 },
            roster = {
                { name = 'Лидер', classFile = 'WARRIOR', role = 'T' },
                { name = 'Гравець', classFile = 'MAGE', role = 'D' },
                { name = 'Alice', classFile = 'PRIEST', role = 'H', reserve = true },
            },
        })
        assert(s ~= nil)
        _G._SID = s.id

        -- main -> reserve increments role need
        local rev0 = s.rev
        assert(S:SetRosterMemberReserve(s.id, 'Гравець', true) == true)
        assert(s.needs.D == 3, 'Expected D need 3 after main->reserve, got ' .. tostring(s.needs.D))
        assert(s.rev == rev0 + 1)

        -- No-op toggle (already in reserve) does not change needs or rev
        assert(S:SetRosterMemberReserve(s.id, 'Гравець', true) == true)
        assert(s.needs.D == 3)
        assert(s.rev == rev0 + 1)

        -- reserve -> main decrements role need
        assert(S:SetRosterMemberReserve(s.id, 'Гравець', false) == true)
        assert(s.needs.D == 2, 'Expected D need 2 after reserve->main, got ' .. tostring(s.needs.D))

        -- Repeated toggles stay balanced
        assert(S:SetRosterMemberReserve(s.id, 'Гравець', true) == true)
        assert(s.needs.D == 3)
        assert(S:SetRosterMemberReserve(s.id, 'Гравець', false) == true)
        assert(s.needs.D == 2)

        -- Zero-floor: moving Alice (H, reserve) -> main when H need is 1 -> 0;
        -- then moving Лидер (T, main) -> reserve -> T need 1, back -> 0;
        -- zero-floor static where need is already 0 must stay 0
        assert(S:SetRosterMemberReserve(s.id, 'Alice', false) == true)
        assert(s.needs.H == 0, 'Expected H need 0, got ' .. tostring(s.needs.H))

        local sZero = S:SaveStatic({
            name = 'Zero Floor 10', size = 10, style = 'casual', loot = 'MS > OS',
            days = { 'Чт' }, timeStart = '20:00', timeEnd = '23:00', open = true,
            needs = { T = 0, H = 0, D = 0 },
            roster = {
                { name = 'Лидер', classFile = 'WARRIOR', role = 'T' },
                { name = 'BenchT', classFile = 'WARRIOR', role = 'T', reserve = true },
            },
        })
        assert(S:SetRosterMemberReserve(sZero.id, 'BenchT', false) == true)
        assert(sZero.needs.T == 0, 'Zero floor must prevent negative T need, got ' .. tostring(sZero.needs.T))

        -- Upper bound: when T+H+D == size, main -> reserve must not exceed size
        local sMax = S:SaveStatic({
            name = 'Max Needs 10', size = 10, style = 'progress', loot = 'MS > OS',
            days = { 'Пт' }, timeStart = '20:00', timeEnd = '23:00', open = true,
            needs = { T = 2, H = 3, D = 5 },
            roster = {
                { name = 'Лидер', classFile = 'WARRIOR', role = 'T' },
                { name = 'DPS1', classFile = 'MAGE', role = 'D' },
            },
        })
        assert(S:SetRosterMemberReserve(sMax.id, 'DPS1', true) == true)
        assert(sMax.needs.D == 5, 'Upper bound must cap D need at size - otherSum, got ' .. tostring(sMax.needs.D))
        assert(sMax.needs.T + sMax.needs.H + sMax.needs.D <= 10)
    ''')

    sid = rl.eval('_G._SID')
    deliver_queue(rl, peer, 'Лидер')
    peer.execute(f'''
        local rec = OldKraken.GuildStatics:GetStatic({sid!r})
        assert(rec ~= nil)
        assert(rec.needs.T == 0 and rec.needs.H == 0 and rec.needs.D == 2)
    ''')


if __name__ == '__main__':
    test_single_canonical_set_roster_member_reserve()
    test_wire_encode_decode_legacy_and_malformed()
    test_reserve_persistence_legacy_protection_and_rl_recovery()
    test_rl_only_movement_accounting_and_invite_exclusion()
    test_stdel_round6_and_untrusted_relay()
    test_gate_and_protocol_ingress_separation_and_unknown_sender_r2()
    test_reserve_toggle_role_needs_accounting_r3()
    print('Statics reserve and compatibility checks passed')
, toc, flags=re.MULTILINE)
    assert match, 'OldKraken.toc must declare a version'
    version = match.group(1)
    lua = make_env(
        player_name='Лидер',
        local_version=version,
        guild_ranks={'Лидер': 0, 'Офіцер': 1},
        isolate_policy=False,
    )
    lua.globals()._release_version = version
    lua.execute('''
        local comm = OldKraken.Communication
        local S = OldKraken.GuildStatics
        if _release_version == '0.5.15' then
            assert(comm.COMPATIBILITY_GATE_ENABLED == true)
            assert(comm.GATE_RECEIVER_ENABLED == true)
            assert(comm.GATE_PUBLISHER_ENABLED == true)
            assert(comm.MIN_SUPPORTED_VERSION == '0.5.15')
            assert(S.PROTOCOL_ENFORCEMENT_ENABLED == true)
            assert(S.USE_GLOBAL_GATE_FLOOR == true)
            assert(S.MIN_PROTOCOL_VERSION == nil)
            assert(S:GetEffectiveMinProtocolVersion() == '0.5.15',
                'Static protocol floor must inherit the exact UI Gate floor')

            assert(comm:CompareVersions('0.5.15-alpha.1', '0.5.15') == -1,
                'A prerelease must remain below the stable floor')

            -- An authorized GM publishes HERE before GATE on the stable build.
            assert(comm:PublishCompatibilityGate(true) == true)
            local hereIndex, gateIndex
            for i, item in ipairs(comm.queue) do
                if item.message == 'OKP^HERE^0.5.15' then hereIndex = i end
                if item.message == 'OKP^GATE^0.5.15^0.5.15' then gateIndex = i end
            end
            assert(hereIndex and gateIndex and hereIndex < gateIndex,
                'Stable publisher must queue presence before policy')

            -- A later authorized stable publisher can raise the shared floor.
            comm:RecordRosterPresence('Офіцер-Forever', '0.5.16')
            assert(comm:RecordCompatibilityGate('Офіцер', '0.5.16', '0.5.16') == true)
            assert(S:GetEffectiveMinProtocolVersion() == '0.5.16',
                'Static ingress must follow a newer accepted global Gate floor')
        elseif _release_version:match('^0.5.15%-alpha%.') then
            assert(comm.COMPATIBILITY_GATE_ENABLED == false)
            assert(comm.GATE_RECEIVER_ENABLED == true)
            assert(comm.GATE_PUBLISHER_ENABLED == false)
            assert(comm.MIN_SUPPORTED_VERSION == nil)
            assert(S.PROTOCOL_ENFORCEMENT_ENABLED == false)
            assert(S.USE_GLOBAL_GATE_FLOOR == false)
            assert(S.MIN_PROTOCOL_VERSION == nil)
            assert(S:GetEffectiveMinProtocolVersion() == nil,
                'Alpha/prerelease must remain outside the stable protocol floor')
        else
            error('Unexpected build version for this release-policy test: ' .. tostring(_release_version))
        end
    ''')

def test_single_canonical_set_roster_member_reserve():
    src = (ROOT / 'GuildStatics.lua').read_text(encoding='utf-8')
    matches = re.findall(r'^function\s+Statics:SetRosterMemberReserve\s*\(', src, flags=re.MULTILINE)
    assert len(matches) == 1, f'Expected exactly 1 SetRosterMemberReserve definition, found {len(matches)}'


def test_wire_encode_decode_legacy_and_malformed():
    lua = make_env('Лидер')
    lua.execute('''
        local S = OldKraken.GuildStatics
        local C = OldKraken.GroupFinder

        -- Modern round-trip with reserve and main members
        local s = {
            id = 'st1', name = 'Raid One', rl = 'Лидер', size = 10, style = 'progress',
            loot = 'MS > OS', days = { 'Ср', 'Нд' }, timeStart = '20:00', timeEnd = '23:00',
            open = true, needs = { T = 1, H = 1, D = 2 }, desc = 'Test',
            rev = 3, updatedAt = 1700000000,
            roster = {
                { name = 'Лидер', classFile = 'WARRIOR', role = 'T', reserve = nil },
                { name = 'Гравець', classFile = 'MAGE', role = 'D', reserve = true },
            },
        }
        local payload = S._encodeStatic(s)
        assert(type(payload) == 'string' and #payload <= 2560)
        local dec, isLegacy = S._decodeStatic(payload)
        assert(dec ~= nil and isLegacy == false)
        assert(dec.roster[1].reserve == nil)
        assert(dec.roster[2].reserve == true)

        -- Empty roster modern payload (18 fields, empty reserveBits)
        local emptyStatic = {
            id = 'st0', name = 'Empty', rl = 'Лидер', size = 10, style = 'casual',
            loot = 'SR', days = { 'Пн' }, timeStart = '19:00', timeEnd = '22:00',
            open = true, needs = { T = 2, H = 2, D = 6 }, desc = '',
            rev = 1, updatedAt = 1700000000, roster = {},
        }
        local p0 = S._encodeStatic(emptyStatic)
        local d0, leg0 = S._decodeStatic(p0)
        assert(d0 ~= nil and leg0 == false and #d0.roster == 0)

        -- Legacy 17 + 3*N payload detection
        local legacyFields = {
            'st1', 'Raid One', 'Лидер', '10', 'progress', 'MS > OS', '0010001',
            '20:00', '23:00', '1', '1', '1', '2', 'Test', '4', '1700000010', '2',
            'Лидер', 'WR', 'T',
            'Гравець', 'MG', 'D',
        }
        local legacyPayload = C._pack(legacyFields)
        local dLeg, flagLeg = S._decodeStatic(legacyPayload)
        assert(dLeg ~= nil and flagLeg == true)
        assert(dLeg.roster[1].reserve == nil and dLeg.roster[2].reserve == nil)

        -- Malformed reserveBits (wrong length)
        local badLenFields = {}
        for i = 1, #legacyFields do badLenFields[i] = legacyFields[i] end
        badLenFields[#badLenFields + 1] = '0'
        assert(S._decodeStatic(C._pack(badLenFields)) == nil, 'Wrong reserveBits length must fail')

        -- Malformed reserveBits (invalid character)
        local badCharFields = {}
        for i = 1, #legacyFields do badCharFields[i] = legacyFields[i] end
        badCharFields[#badCharFields + 1] = '02'
        assert(S._decodeStatic(C._pack(badCharFields)) == nil, 'Invalid reserveBits char must fail')

        -- Truncated payload
        local truncFields = {}
        for i = 1, #legacyFields - 1 do truncFields[i] = legacyFields[i] end
        assert(S._decodeStatic(C._pack(truncFields)) == nil, 'Truncated payload must fail')

        -- Oversized payload (> 2560 B)
        local huge = {
            id = 'stbig', name = string.rep('A', 60), rl = 'Лидер', size = 40, style = 'progress',
            loot = string.rep('L', 32), days = { 'Ср' }, timeStart = '20:00', timeEnd = '23:00',
            open = true, needs = { T = 1, H = 1, D = 1 }, desc = string.rep('D', 180),
            rev = 1, updatedAt = 1700000000, roster = {},
        }
        for i = 1, 40 do
            huge.roster[i] = { name = string.rep('N', 60) .. tostring(i), classFile = 'WARRIOR', role = 'D', reserve = true }
        end
        assert(S._encodeStatic(huge) == nil, 'Oversized payload > 2560 B must return nil')
    ''')


def test_reserve_persistence_legacy_protection_and_rl_recovery():
    rl = make_env('Лидер')
    peer = make_env('Peer')

    rl.execute('''
        local S = OldKraken.GuildStatics
        local s, err = S:SaveStatic({
            name = 'Karazhan 10', size = 10, style = 'progress', loot = 'MS > OS',
            days = { 'Ср' }, timeStart = '20:00', timeEnd = '23:00', open = true,
            needs = { T = 1, H = 2, D = 5 },
            roster = {
                { name = 'Лидер', classFile = 'WARRIOR', role = 'T' },
                { name = 'Гравець', classFile = 'MAGE', role = 'D', reserve = true },
            },
        })
        assert(s ~= nil, err)
        _G._SID = s.id

        -- Edit static: must preserve reserve flag
        local edited = S:SaveStatic({
            id = s.id, name = 'Karazhan 10 Updated', size = 10, style = 'progress', loot = 'MS > OS',
            days = { 'Ср' }, timeStart = '20:00', timeEnd = '23:00', open = true,
            needs = { T = 1, H = 2, D = 5 },
        })
        assert(edited ~= nil)
        assert(S:IsReserveMember(s.id, 'Гравець') == true)
        local mainC, resC, totC = S:GetRosterCounts(s.id)
        assert(mainC == 1 and resC == 1 and totC == 2)
    ''')
    sid = rl.eval('_G._SID')
    deliver_queue(rl, peer, 'Лидер')

    # Legacy 17+3*N STUPD from RL must NOT erase known reserve on peer
    inject_protocol(
        peer,
        'STUPD',
        f"OldKraken.GroupFinder._pack({{ {sid!r}, 'Karazhan 10 Legacy', 'Лидер', '10', 'progress', 'MS > OS', '0010000', '20:00', '23:00', '1', '1', '2', '5', 'Legacy desc', '9', '1700000100', '2', 'Лидер', 'WR', 'T', 'Гравець', 'MG', 'D' }})",
        'Лидер',
    )
    peer.execute(f'''
        local S = OldKraken.GuildStatics
        assert(S:IsReserveMember({sid!r}, 'Гравець') == true, 'Legacy payload must NOT erase known reserve')
    ''')

    # RL loses local DB (simulated reload wipe) and recovers via peer STRELAY with reserve intact
    rl.execute(f'''
        OldKraken.DB.statics.guilds['Forever\\001Old Kraken'].items = {{}}
        OldKraken.DB.statics.guilds['Forever\\001Old Kraken'].tombstones = {{}}
        assert(OldKraken.GuildStatics:GetStatic({sid!r}) == nil)
    ''')
    peer.execute(f'''
        local S = OldKraken.GuildStatics
        local s = S:GetStatic({sid!r})
        assert(s ~= nil)
        local p = S._encodeStatic(s)
        OldKraken.Communication:SendProtocol('STRELAY', p)
    ''')
    deliver_queue(peer, rl, 'Peer')
    rl.execute(f'''
        local S = OldKraken.GuildStatics
        local recovered = S:GetStatic({sid!r})
        assert(recovered ~= nil and not recovered.relayed, 'Original RL must recover authoritative static')
        assert(S:IsReserveMember({sid!r}, 'Гравець') == true, 'Recovery must preserve reserve state')
    ''')


def test_rl_only_movement_accounting_and_invite_exclusion():
    rl = make_env('Лидер')
    peer = make_env('Гравець')

    rl.execute('''
        local S = OldKraken.GuildStatics
        local s = S:SaveStatic({
            name = 'ZulGurub 10', size = 10, style = 'casual', loot = 'MS > OS',
            days = { 'Пт' }, timeStart = '20:00', timeEnd = '23:00', open = true,
            needs = { T = 0, H = 1, D = 2 },
            roster = {
                { name = 'Лидер', classFile = 'WARRIOR', role = 'T' },
                { name = 'Гравець', classFile = 'MAGE', role = 'D' },
                { name = 'Alice', classFile = 'PRIEST', role = 'H', reserve = true },
            },
        })
        assert(s ~= nil)
        _G._SID = s.id

        -- InviteAll must exclude Alice (reserve) and include Гравець (main)
        assert(S:HasInvitableMembers(s.id) == true)
        local invList = S:GetInvitableMembers(s.id)
        assert(#invList == 1 and invList[1] == 'Гравець')
        assert(S:InviteAll(s.id) == true)
        local invited = GetInvited()
        assert(#invited == 1 and invited[1] == 'Гравець')

        -- Move Гравець to reserve -> InviteAll has no invitable main members
        ClearInvited()
        assert(S:SetRosterMemberReserve(s.id, 'Гравець', true) == true)
        assert(S:IsReserveMember(s.id, 'Гравець') == true)
        assert(S:HasInvitableMembers(s.id) == false)
        assert(S:InviteAll(s.id) == false)

        -- Move Alice to main -> succeeds since mainCount=1 < size=10
        assert(S:SetRosterMemberReserve(s.id, 'Alice', false) == true)
        assert(S:IsReserveMember(s.id, 'Alice') == false)
        local inv2 = S:GetInvitableMembers(s.id)
        assert(#inv2 == 1 and inv2[1] == 'Alice')
    ''')
    sid = rl.eval('_G._SID')
    deliver_queue(rl, peer, 'Лидер')

    # Non-RL cannot mutate reserve
    peer.execute(f'''
        local ok, err = OldKraken.GuildStatics:SetRosterMemberReserve({sid!r}, 'Alice', true)
        assert(ok == false and err == 'forbidden')
    ''')

    # Application acceptance into reserve vs main, and main_full guard
    rl.execute('''
        local S = OldKraken.GuildStatics
        local roster = {}
        for i = 1, 10 do
            roster[i] = { name = 'Main' .. i, classFile = 'WARRIOR', role = 'D' }
        end
        roster[11] = { name = 'Bench1', classFile = 'MAGE', role = 'D', reserve = true }
        local s = S:SaveStatic({
            name = 'Full10', size = 10, style = 'progress', loot = 'MS > OS',
            days = { 'Сб' }, timeStart = '20:00', timeEnd = '23:00', open = true,
            needs = { T = 0, H = 0, D = 2 },
            roster = roster,
        })
        assert(s ~= nil)
        -- Promoting Bench1 to main when mainCount==10 must fail with main_full
        local ok, err = S:SetRosterMemberReserve(s.id, 'Bench1', false)
        assert(ok == false and err == 'main_full')

        -- AnnounceStatic uses mainCount (10 >= 10) -> "набір у резерв"
        ClearSentChat()
        assert(S:AnnounceStatic(s.id) == true)
        local chat = GetSentChat()
        assert(#chat == 1 and chat[1].msg:find('набір у резерв', 1, true) ~= nil)

        -- Accepting a full-attendance applicant when main is full adds them as reserve without decrementing needs
        local okApp = S:SubmitApplication(s.id, {
            applicant = 'LateJoiner', classFile = 'PRIEST', level = 60, role = 'D', attendance = 'full', note = ''
        })
        assert(okApp == true)
        local inbox = S:GetInboxForStatic(s.id)
        assert(#inbox == 1)
        assert(S:DecideApplication(inbox[1].id, 'accepted') == true)
        assert(S:IsReserveMember(s.id, 'LateJoiner') == true)
        local updated = S:GetStatic(s.id)
        assert(updated.needs.D == 2, 'Needs must not decrement when placed in reserve')
    ''')


def test_stdel_round6_and_untrusted_relay():
    rl = make_env('Лидер')
    victim = make_env('Гравець')

    rl.execute('''
        local S = OldKraken.GuildStatics
        local s = S:SaveStatic({
            name = 'ToDelete', size = 10, style = 'progress', loot = 'MS > OS',
            days = { 'Ср' }, timeStart = '20:00', timeEnd = '23:00', open = true,
            needs = { T = 1, H = 1, D = 2 },
            roster = { { name = 'Лидер', classFile = 'WARRIOR', role = 'T' } },
        })
        _G._SID = s.id
    ''')
    sid = rl.eval('_G._SID')
    deliver_queue(rl, victim, 'Лидер')

    # Equal/older STDEL on authoritative static must be rejected
    inject_protocol(victim, 'STDEL', f"OldKraken.GroupFinder._pack({{ {sid!r}, 'Лидер', '1', '1700000050' }})", 'Лидер')
    victim.execute(f'''
        local S = OldKraken.GuildStatics
        assert(S:GetStatic({sid!r}) ~= nil, 'Equal-rev STDEL must not delete authoritative static')
    ''')

    # Untrusted relay with inflated rev=999 cannot veto RL-origin STDEL rev=2
    victim2 = make_env('Alice')
    inject_protocol(
        victim2,
        'STRELAY',
        f"OldKraken.GuildStatics._encodeStatic({{ id = {sid!r}, name = 'ToDelete', rl = 'Лидер', size = 10, style = 'progress', loot = 'MS > OS', days = {{ 'Ср' }}, timeStart = '20:00', timeEnd = '23:00', open = true, needs = {{ T = 1, H = 1, D = 2 }}, desc = '', rev = 999, updatedAt = 1700000010, roster = {{ {{ name = 'Лидер', classFile = 'WARRIOR', role = 'T' }} }} }})",
        'Peer',
    )
    victim2.execute(f'''
        local S = OldKraken.GuildStatics
        assert(S:GetStatic({sid!r}) ~= nil and S:GetStatic({sid!r}).relayed == true)
    ''')
    inject_protocol(victim2, 'STDEL', f"OldKraken.GroupFinder._pack({{ {sid!r}, 'Лидер', '2', '1700000060' }})", 'Лидер')
    victim2.execute(f'''
        assert(OldKraken.GuildStatics:GetStatic({sid!r}) == nil, 'Untrusted relay rev=999 must not veto RL STDEL rev=2')
    ''')


def test_gate_and_protocol_ingress_separation_and_unknown_sender_r2():
    # 1. Isolated unit-test baseline; actual alpha/release defaults are checked separately.
    lua = make_env('Лидер', local_version='0.5.15')
    lua.execute('''
        local comm = OldKraken.Communication
        local S = OldKraken.GuildStatics
        assert(comm.COMPATIBILITY_GATE_ENABLED == false)
        assert(comm.GATE_PUBLISHER_ENABLED == false)
        assert(comm.MIN_SUPPORTED_VERSION == nil)
        assert(S.PROTOCOL_ENFORCEMENT_ENABLED == false)
        assert(S.MIN_PROTOCOL_VERSION == nil)
        assert(S:GetEffectiveMinProtocolVersion() == nil)
    ''')

    # 2. Publisher lifecycle (authorized officer/GM publishes OKP^GATE^ when enabled; non-officer cannot)
    pub = make_env('Лидер', local_version='0.5.15')
    pub.execute('''
        local comm = OldKraken.Communication
        comm.COMPATIBILITY_GATE_ENABLED = true
        comm.GATE_PUBLISHER_ENABLED = true
        comm.MIN_SUPPORTED_VERSION = '0.5.14'
        assert(comm:PublishCompatibilityGate(true) == true)
    ''')
    old_client = make_env('Гравець', local_version='0.5.13')
    old_client.execute('''
        OldKraken.Communication.COMPATIBILITY_GATE_ENABLED = true
        OldKraken.Communication:RecordRosterPresence('Лидер', '0.5.15')
    ''')
    deliver_queue(pub, old_client, 'Лидер')
    old_client.execute('''
        local state = OldKraken.Communication:GetCompatibilityGateState()
        assert(state.blocked == true and state.minVersion == '0.5.14')
        -- UI Gate alone does NOT enforce static protocol ingress
        assert(OldKraken.GuildStatics.PROTOCOL_ENFORCEMENT_ENABLED == false)
    ''')

    # 3. Independent protocol ingress enforcement (tested for both 0.5.14 and 0.5.15 floors)
    for floor_ver in ('0.5.14', '0.5.15'):
        rx = make_env('Лидер', local_version='0.5.15')
        rx.execute(f'''
            local comm = OldKraken.Communication
            local S = OldKraken.GuildStatics
            local C = OldKraken.GroupFinder
            -- UI Gate remains OFF while protocol enforcement is ON
            assert(comm.COMPATIBILITY_GATE_ENABLED == false)
            S.PROTOCOL_ENFORCEMENT_ENABLED = true
            S.MIN_PROTOCOL_VERSION = {floor_ver!r}

            local oldSender = ({floor_ver!r} == '0.5.14') and '0.5.13' or '0.5.14'
            comm:RecordRosterPresence('OldPeer', oldSender)
            comm:RecordRosterPresence('Peer', {floor_ver!r})

            local seq = 0
            local function sendStaticKind(kind, sender, id, rev)
                seq = seq + 1
                local st = {{
                    id = id, name = 'Test ' .. id, rl = (kind == 'STRELAY') and 'Peer' or sender,
                    size = 10, style = 'progress', loot = 'MS > OS',
                    days = {{ 'Ср' }}, timeStart = '20:00', timeEnd = '23:00',
                    open = true, needs = {{ T = 1, H = 1, D = 2 }}, desc = '',
                    rev = rev, updatedAt = 1700000000,
                    roster = {{ {{ name = sender, classFile = 'WARRIOR', role = 'T' }} }},
                }}
                local p = S._encodeStatic(st)
                local total = math.max(1, math.ceil(#p / 80))
                local msgId = '1700000000-123456-' .. tostring(seq)
                for part = 1, total do
                    local chunk = p:sub((part - 1) * 80 + 1, part * 80)
                    local hex = chunk:gsub('.', function(ch) return string.format('%02X', string.byte(ch)) end)
                    comm:OnAddonMessage('OLDKRKN', string.format('GF2^%s^%s^%d^%d^%s', kind, msgId, part, total, hex), 'GUILD', sender)
                end
            end

            -- Reject known-old sender on STNEW, STUPD, STSYNC, STRELAY
            for _, kind in ipairs({{ 'STNEW', 'STUPD', 'STSYNC', 'STRELAY' }}) do
                sendStaticKind(kind, 'OldPeer', 'old_' .. kind, 1)
                assert(S:GetStatic('old_' .. kind) == nil, kind .. ' from known-old sender must be rejected')
            end

            -- Accept floor-compliant sender for STNEW, then reject STDEL from OldPeer
            sendStaticKind('STNEW', 'Peer', 'valid1', 1)
            assert(S:GetStatic('valid1') ~= nil)
            local delP = C._pack({{ 'valid1', 'Peer', '2', '1700000050' }})
            local dmsg = 'GF2^STDEL^del1^1^1^' .. delP:gsub('.', function(ch) return string.format('%02X', string.byte(ch)) end)
            comm:OnAddonMessage('OLDKRKN', dmsg, 'GUILD', 'OldPeer')
            assert(S:GetStatic('valid1') ~= nil, 'STDEL from known-old sender must be rejected')

            -- STAPP remains outside static snapshot ingress gate
            local appP = C._pack({{ 'ap1', 'valid1', 'OldPeer', 'WARRIOR', '60', 'T', 'full', '', '1700000010' }})
            local amsg = 'GF2^STAPP^ap1^1^1^' .. appP:gsub('.', function(ch) return string.format('%02X', string.byte(ch)) end)
            -- Make Лидер the RL of valid2 so inboxApps can receive STAPP from OldPeer
            local s2 = S:SaveStatic({{
                name = 'OwnStatic', size = 10, style = 'progress', loot = 'MS > OS',
                days = {{ 'Ср' }}, timeStart = '20:00', timeEnd = '23:00', open = true,
                needs = {{ T = 1, H = 1, D = 2 }},
                roster = {{ {{ name = 'Лидер', classFile = 'WARRIOR', role = 'T' }} }},
            }})
            local appP2 = C._pack({{ 'ap2', s2.id, 'OldPeer', 'WARRIOR', '60', 'T', 'full', '', '1700000010' }})
            local amsg2 = 'GF2^STAPP^1700000000-123456-99^1^1^' .. appP2:gsub('.', function(ch) return string.format('%02X', string.byte(ch)) end)
            comm:OnAddonMessage('OLDKRKN', amsg2, 'WHISPER', 'OldPeer')
            assert(#S:GetInboxForStatic(s2.id) == 1, 'STAPP must remain outside static snapshot ingress gate')
        ''')

    # 4. All 5 r2 unknown-sender recovery retry scenarios
    # Scenario 1: Unrelated sender event does not clear tracked sender or call RequestSync
    u1 = make_env('Лидер', local_version='0.5.15')
    u1.execute('''
        local comm = OldKraken.Communication
        local S = OldKraken.GuildStatics
        S.PROTOCOL_ENFORCEMENT_ENABLED = true
        S.MIN_PROTOCOL_VERSION = '0.5.15'
    ''')
    inject_protocol(u1, 'STUPD', "OldKraken.GuildStatics._encodeStatic({ id = 'u1', name = 'Unknown1', rl = 'Alice', size = 10, style = 'progress', loot = 'MS > OS', days = { 'Ср' }, timeStart = '20:00', timeEnd = '23:00', open = true, needs = { T = 1, H = 1, D = 2 }, desc = '', rev = 1, updatedAt = 1700000000, roster = { { name = 'Alice', classFile = 'WARRIOR', role = 'T' } } })", 'Alice')
    u1.execute('''
        local comm = OldKraken.Communication
        local S = OldKraken.GuildStatics
        assert(S:GetStatic('u1') == nil, 'Unknown sender must fail closed')
        local pending = S._GetPendingUnknownSyncSenders()
        assert(pending['Alice'] == true)

        comm.queue = {}
        -- Unrelated sender Bob resolves; Alice is still unknown
        comm:OnAddonMessage('OLDKRKN', 'OKP^HERE^0.5.15', 'GUILD', 'Bob')
        assert(pending['Alice'] == true, 'Unrelated roster event must not clear Alice')
        assert(#comm.queue == 0, 'Unrelated roster event must not queue STQ')
    ''')

    # Scenario 2: Active 30-second throttle keeps resolved sender pending until throttle clears
    u2 = make_env('Лидер', local_version='0.5.15')
    u2.execute('''
        local comm = OldKraken.Communication
        local S = OldKraken.GuildStatics
        S.PROTOCOL_ENFORCEMENT_ENABLED = true
        S.MIN_PROTOCOL_VERSION = '0.5.15'
        assert(S:RequestSync(true) == true)
        comm.queue = {}
    ''')
    inject_protocol(u2, 'STUPD', "OldKraken.GuildStatics._encodeStatic({ id = 'u2', name = 'Unknown2', rl = 'Alice', size = 10, style = 'progress', loot = 'MS > OS', days = { 'Ср' }, timeStart = '20:00', timeEnd = '23:00', open = true, needs = { T = 1, H = 1, D = 2 }, desc = '', rev = 1, updatedAt = 1700000000, roster = { { name = 'Alice', classFile = 'WARRIOR', role = 'T' } } })", 'Alice')
    u2.execute('''
        local comm = OldKraken.Communication
        local S = OldKraken.GuildStatics
        local pending = S._GetPendingUnknownSyncSenders()
        assert(pending['Alice'] == true)

        -- Alice resolves while 30s throttle is active
        comm.queue = {}
        comm:OnAddonMessage('OLDKRKN', 'OKP^HERE^0.5.15', 'GUILD', 'Alice')
        assert(pending['Alice'] == true, 'Resolved sender must stay pending when throttled')
        assert(#comm.queue == 0)

        -- Advance past 30s throttle and trigger ROSTER_ADDON_CHANGED
        AdvanceTime(31)
        OldKraken:Fire('ROSTER_ADDON_CHANGED')
        assert(pending['Alice'] == nil, 'Resolved sender must clear after STQ succeeds')
        assert(#comm.queue == 1 and comm.queue[1].message:find('GF2^STQ^', 1, true) == 1)
    ''')

    # Scenario 3: Queue length > 8 keeps resolved sender pending until queue drains <= 8
    u3 = make_env('Лидер', local_version='0.5.15')
    u3.execute('''
        local comm = OldKraken.Communication
        local S = OldKraken.GuildStatics
        S.PROTOCOL_ENFORCEMENT_ENABLED = true
        S.MIN_PROTOCOL_VERSION = '0.5.15'
    ''')
    inject_protocol(u3, 'STUPD', "OldKraken.GuildStatics._encodeStatic({ id = 'u3', name = 'Unknown3', rl = 'Alice', size = 10, style = 'progress', loot = 'MS > OS', days = { 'Ср' }, timeStart = '20:00', timeEnd = '23:00', open = true, needs = { T = 1, H = 1, D = 2 }, desc = '', rev = 1, updatedAt = 1700000000, roster = { { name = 'Alice', classFile = 'WARRIOR', role = 'T' } } })", 'Alice')
    u3.execute('''
        local comm = OldKraken.Communication
        local S = OldKraken.GuildStatics
        local pending = S._GetPendingUnknownSyncSenders()

        -- Fill queue above 8
        comm.queue = {}
        for i = 1, 9 do comm.queue[i] = { kind = 'DUMMY' } end
        comm:OnAddonMessage('OLDKRKN', 'OKP^HERE^0.5.15', 'GUILD', 'Alice')
        assert(pending['Alice'] == true, 'Resolved sender must stay pending when queue > 8')
        assert(#comm.queue == 9)

        -- Drain queue <= 8 and fire ROSTER_ADDON_CHANGED
        comm.queue = {}
        OldKraken:Fire('ROSTER_ADDON_CHANGED')
        assert(pending['Alice'] == nil, 'Resolved sender must clear once queue <= 8 allows STQ')
        assert(#comm.queue == 1 and comm.queue[1].message:find('GF2^STQ^', 1, true) == 1)
    ''')

    # Scenario 4: Multiple pending senders (Alice resolves, Carol stays nil)
    u4 = make_env('Лидер', local_version='0.5.15')
    u4.execute('''
        local S = OldKraken.GuildStatics
        S.PROTOCOL_ENFORCEMENT_ENABLED = true
        S.MIN_PROTOCOL_VERSION = '0.5.15'
    ''')
    for sender_name in ('Alice', 'Carol'):
        inject_protocol(
            u4,
            'STUPD',
            f"OldKraken.GuildStatics._encodeStatic({{ id = 'm_{sender_name}', name = 'S {sender_name}', rl = {sender_name!r}, size = 10, style = 'progress', loot = 'MS > OS', days = {{ 'Ср' }}, timeStart = '20:00', timeEnd = '23:00', open = true, needs = {{ T = 1, H = 1, D = 2 }}, desc = '', rev = 1, updatedAt = 1700000000, roster = {{ {{ name = {sender_name!r}, classFile = 'WARRIOR', role = 'T' }} }} }})",
            sender_name,
        )
    u4.execute('''
        local comm = OldKraken.Communication
        local S = OldKraken.GuildStatics
        local pending = S._GetPendingUnknownSyncSenders()
        assert(pending['Alice'] == true and pending['Carol'] == true)

        comm.queue = {}
        comm:OnAddonMessage('OLDKRKN', 'OKP^HERE^0.5.15', 'GUILD', 'Alice')
        assert(pending['Alice'] == nil, 'Alice resolved and STQ queued -> Alice cleared')
        assert(pending['Carol'] == true, 'Carol still unknown -> Carol remains pending')
        assert(#comm.queue == 1 and comm.queue[1].message:find('GF2^STQ^', 1, true) == 1)
    ''')

    # Scenario 5: One-shot STUPD -> presence resolution -> STQ -> STSYNC recovery sequence
    sender = make_env('Alice', local_version='0.5.15')
    receiver = make_env('Лидер', local_version='0.5.15')
    receiver.execute('''
        OldKraken.GuildStatics.PROTOCOL_ENFORCEMENT_ENABLED = true
        OldKraken.GuildStatics.MIN_PROTOCOL_VERSION = '0.5.15'
    ''')
    sender.execute('''
        local s = OldKraken.GuildStatics:SaveStatic({
            name = 'Recovery Raid', size = 10, style = 'progress', loot = 'MS > OS',
            days = { 'Ср' }, timeStart = '20:00', timeEnd = '23:00', open = true,
            needs = { T = 1, H = 1, D = 2 },
            roster = {
                { name = 'Alice', classFile = 'WARRIOR', role = 'T' },
                { name = 'Гравець', classFile = 'MAGE', role = 'D', reserve = true },
            },
        })
        _G._SID = s.id
    ''')
    sid = sender.eval('_G._SID')
    # Receiver gets STNEW before Alice's version is known -> rejected + OKP^QUERY queued
    deliver_queue(sender, receiver, 'Alice')
    receiver.execute(f'''
        assert(OldKraken.GuildStatics:GetStatic({sid!r}) == nil)
        assert(OldKraken.GuildStatics._GetPendingUnknownSyncSenders()['Alice'] == true)
    ''')
    # Deliver receiver's OKP^QUERY to sender -> sender queues OKP^HERE^0.5.15
    deliver_queue(receiver, sender, 'Лидер')
    # Deliver sender's OKP^HERE^0.5.15 to receiver -> triggers STQ
    deliver_queue(sender, receiver, 'Alice')
    # Deliver receiver's STQ to sender -> sender queues STSYNC
    deliver_queue(receiver, sender, 'Лидер')
    # Deliver sender's STSYNC to receiver -> receiver now knows Alice is 0.5.15 and accepts STSYNC!
    deliver_queue(sender, receiver, 'Alice')
    receiver.execute(f'''
        local S = OldKraken.GuildStatics
        local rec = S:GetStatic({sid!r})
        assert(rec ~= nil, 'STSYNC must be accepted after presence resolution')
        assert(S:IsReserveMember({sid!r}, 'Гравець') == true)
        assert(S._GetPendingUnknownSyncSenders()['Alice'] == nil)
    ''')


def test_reserve_toggle_role_needs_accounting_r3():
    rl = make_env('Лидер')
    peer = make_env('Гравець')

    rl.execute('''
        local S = OldKraken.GuildStatics
        local s = S:SaveStatic({
            name = 'Needs Accounting 10', size = 10, style = 'progress', loot = 'MS > OS',
            days = { 'Ср' }, timeStart = '20:00', timeEnd = '23:00', open = true,
            needs = { T = 0, H = 1, D = 2 },
            roster = {
                { name = 'Лидер', classFile = 'WARRIOR', role = 'T' },
                { name = 'Гравець', classFile = 'MAGE', role = 'D' },
                { name = 'Alice', classFile = 'PRIEST', role = 'H', reserve = true },
            },
        })
        assert(s ~= nil)
        _G._SID = s.id

        -- main -> reserve increments role need
        local rev0 = s.rev
        assert(S:SetRosterMemberReserve(s.id, 'Гравець', true) == true)
        assert(s.needs.D == 3, 'Expected D need 3 after main->reserve, got ' .. tostring(s.needs.D))
        assert(s.rev == rev0 + 1)

        -- No-op toggle (already in reserve) does not change needs or rev
        assert(S:SetRosterMemberReserve(s.id, 'Гравець', true) == true)
        assert(s.needs.D == 3)
        assert(s.rev == rev0 + 1)

        -- reserve -> main decrements role need
        assert(S:SetRosterMemberReserve(s.id, 'Гравець', false) == true)
        assert(s.needs.D == 2, 'Expected D need 2 after reserve->main, got ' .. tostring(s.needs.D))

        -- Repeated toggles stay balanced
        assert(S:SetRosterMemberReserve(s.id, 'Гравець', true) == true)
        assert(s.needs.D == 3)
        assert(S:SetRosterMemberReserve(s.id, 'Гравець', false) == true)
        assert(s.needs.D == 2)

        -- Zero-floor: moving Alice (H, reserve) -> main when H need is 1 -> 0;
        -- then moving Лидер (T, main) -> reserve -> T need 1, back -> 0;
        -- zero-floor static where need is already 0 must stay 0
        assert(S:SetRosterMemberReserve(s.id, 'Alice', false) == true)
        assert(s.needs.H == 0, 'Expected H need 0, got ' .. tostring(s.needs.H))

        local sZero = S:SaveStatic({
            name = 'Zero Floor 10', size = 10, style = 'casual', loot = 'MS > OS',
            days = { 'Чт' }, timeStart = '20:00', timeEnd = '23:00', open = true,
            needs = { T = 0, H = 0, D = 0 },
            roster = {
                { name = 'Лидер', classFile = 'WARRIOR', role = 'T' },
                { name = 'BenchT', classFile = 'WARRIOR', role = 'T', reserve = true },
            },
        })
        assert(S:SetRosterMemberReserve(sZero.id, 'BenchT', false) == true)
        assert(sZero.needs.T == 0, 'Zero floor must prevent negative T need, got ' .. tostring(sZero.needs.T))

        -- Upper bound: when T+H+D == size, main -> reserve must not exceed size
        local sMax = S:SaveStatic({
            name = 'Max Needs 10', size = 10, style = 'progress', loot = 'MS > OS',
            days = { 'Пт' }, timeStart = '20:00', timeEnd = '23:00', open = true,
            needs = { T = 2, H = 3, D = 5 },
            roster = {
                { name = 'Лидер', classFile = 'WARRIOR', role = 'T' },
                { name = 'DPS1', classFile = 'MAGE', role = 'D' },
            },
        })
        assert(S:SetRosterMemberReserve(sMax.id, 'DPS1', true) == true)
        assert(sMax.needs.D == 5, 'Upper bound must cap D need at size - otherSum, got ' .. tostring(sMax.needs.D))
        assert(sMax.needs.T + sMax.needs.H + sMax.needs.D <= 10)
    ''')

    sid = rl.eval('_G._SID')
    deliver_queue(rl, peer, 'Лидер')
    peer.execute(f'''
        local rec = OldKraken.GuildStatics:GetStatic({sid!r})
        assert(rec ~= nil)
        assert(rec.needs.T == 0 and rec.needs.H == 0 and rec.needs.D == 2)
    ''')


if __name__ == '__main__':
    test_single_canonical_set_roster_member_reserve()
    test_wire_encode_decode_legacy_and_malformed()
    test_reserve_persistence_legacy_protection_and_rl_recovery()
    test_rl_only_movement_accounting_and_invite_exclusion()
    test_stdel_round6_and_untrusted_relay()
    test_gate_and_protocol_ingress_separation_and_unknown_sender_r2()
    test_reserve_toggle_role_needs_accounting_r3()
    print('Statics reserve and compatibility checks passed')
