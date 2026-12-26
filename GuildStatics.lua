-- Guild Statics domain logic, validation, SavedVariables storage, and GUILD/WHISPER sync.
OldKraken = OldKraken or {}
local T = OldKraken.Translate or function(text) return text end

local Statics = {}
OldKraken.GuildStatics = Statics

local comm = OldKraken.Communication
local codec = OldKraken.GroupFinder

local MAX_STATICS = 100
local MAX_WRITER_ROSTER = 248
local MAX_NAME_BYTES = 60
local MAX_LOOT_BYTES = 32
local MAX_DESC_BYTES = 180
local MAX_NOTE_BYTES = 150
local ANNOUNCE_COOLDOWN = 600
local SYNC_THROTTLE = 30
local TOMBSTONE_TTL = 604800

local DAYS_ORDER = { 'Пн', 'Вт', 'Ср', 'Чт', 'Пт', 'Сб', 'Нд' }
local DAY_INDEX = {}
for i = 1, #DAYS_ORDER do DAY_INDEX[DAYS_ORDER[i]] = i end

local VALID_SIZES = { [10] = true, [20] = true, [40] = true }
local VALID_STYLES = { progress = true, casual = true, hardcore = true }
local VALID_ROLES = { T = true, H = true, D = true }
local VALID_ATTENDANCE = { full = true, partial = true, reserve = true }

local function normalizeItemLevel(value)
    local n = tonumber(value)
    if not n or n ~= n or n == math.huge or n == -math.huge then return nil end
    n = math.floor(n + 0.5)
    if n < 1 or n > 999 then return nil end
    return n
end

local CLASS_TO_CODE = {
    WARRIOR = 'WR', PALADIN = 'PL', HUNTER = 'HT', ROGUE = 'RG', PRIEST = 'PR',
    DEATHKNIGHT = 'DK', SHAMAN = 'SH', MAGE = 'MG', WARLOCK = 'WL', DRUID = 'DR',
}
local CODE_TO_CLASS = {}
for k, v in pairs(CLASS_TO_CODE) do CODE_TO_CLASS[v] = k end

local CYRILLIC_LOWER = {
    ['\208\129'] = '\209\145', -- Ё -> ё
    ['\208\132'] = '\209\148', -- Є -> є
    ['\208\134'] = '\209\150', -- І -> і
    ['\208\135'] = '\209\151', -- Ї -> ї
    ['\210\144'] = '\210\145', -- Ґ -> ґ
}
for b = 144, 159 do
    CYRILLIC_LOWER['\208' .. string.char(b)] = '\208' .. string.char(b + 32) -- А-П -> а-п
end
for b = 160, 175 do
    CYRILLIC_LOWER['\208' .. string.char(b)] = '\209' .. string.char(b - 32) -- Р-Я -> р-я
end

local active, scopeKey, storage, identity = false, nil, nil, nil
local seq = 0
local lastSyncQueryAt = -SYNC_THROTTLE
local lastSyncReplyAt = -30
local pendingStaticRelays = {}
local recentStaticRelayAt = {}
local pendingUnknownSyncSenders = {}
local nextApplicationAttempt = {}
local pendingFaRelays = {}
local recentFaRelayAt = {}
local RELAY_RECENT_WINDOW = 30
local nextFaInviteAttempt = {}

Statics.PROTOCOL_ENFORCEMENT_ENABLED = false
Statics.MIN_PROTOCOL_VERSION = nil
Statics.USE_GLOBAL_GATE_FLOOR = false

local function nowTime()
    return type(GetServerTime) == 'function' and GetServerTime() or os.time()
end

local function chatInfo(msg)
    if OldKraken.Print then
        OldKraken:Print(msg)
    elseif type(print) == 'function' then
        print('|cff2ec4b6Old Kraken|r: ' .. tostring(msg or ''))
    end
end

local function chatError(msg)
    if OldKraken.PrintError then
        OldKraken:PrintError(msg)
    elseif type(print) == 'function' then
        print('|cffff5555Old Kraken|r: ' .. tostring(msg or ''))
    end
end

local function isSecret(v)
    return type(issecretvalue) == 'function' and issecretvalue(v)
end

local function validText(s, low, high)
    if isSecret(s) or type(s) ~= 'string' then return false end
    return #s >= low and #s <= high and not s:find('[%z\1-\31\127]')
end

local function sanitizeSingleLineUtf8(s, maxBytes)
    if isSecret(s) or type(s) ~= 'string' then return '' end
    s = s:gsub('[\r\n]+', ' '):gsub('[%z\1-\31\127]', '')
    s = s:match('^%s*(.-)%s*$') or ''
    if #s <= maxBytes then return s end
    local cut = maxBytes
    local nextByte = s:byte(cut + 1)
    if nextByte and nextByte >= 128 and nextByte <= 191 then
        while cut > 0 and s:byte(cut) >= 128 and s:byte(cut) <= 191 do
            cut = cut - 1
        end
        if cut > 0 and s:byte(cut) >= 192 then
            cut = cut - 1
        end
    end
    return s:sub(1, cut):match('^(.-)%s*$') or ''
end

function Statics:Utf8Lower(s)
    if type(s) ~= 'string' then return '' end
    local out = {}
    local i, len = 1, #s
    while i <= len do
        local b = s:byte(i)
        if b < 128 then
            out[#out + 1] = string.lower(s:sub(i, i))
            i = i + 1
        elseif b >= 192 and b <= 223 and i + 1 <= len then
            local pair = s:sub(i, i + 1)
            out[#out + 1] = CYRILLIC_LOWER[pair] or pair
            i = i + 2
        elseif b >= 224 and b <= 239 and i + 2 <= len then
            out[#out + 1] = s:sub(i, i + 2)
            i = i + 3
        elseif b >= 240 and b <= 247 and i + 3 <= len then
            out[#out + 1] = s:sub(i, i + 3)
            i = i + 4
        else
            out[#out + 1] = s:sub(i, i)
            i = i + 1
        end
    end
    return table.concat(out)
end

function Statics:BuildArmoryUrl(name)
    local clean = sanitizeSingleLineUtf8(name, 80)
    if clean == '' then return '' end
    local lowered = self:Utf8Lower(clean):gsub('%s+', '-')
    local encoded = lowered:gsub('([^a-z0-9%-_%.~])', function(ch)
        return string.format('%%%02X', string.byte(ch))
    end)
    return 'https://worldofwarcraft.blizzard.com/en-us/forever/eu/armory/character/' .. encoded
end

function Statics:TrimUtf8(s, maxBytes)
    return sanitizeSingleLineUtf8(s, maxBytes)
end

local function playerIdentity()
    if type(UnitName) ~= 'function' then return nil end
    local a, b = UnitName('player')
    if isSecret(a) or type(a) ~= 'string' or a == '' then return nil end
    if not isSecret(b) and type(b) == 'string' and b ~= '' then
        return a .. ' ' .. b
    end
    return a
end

local function resolveScope()
    local db = OldKraken.DB
    if type(db) ~= 'table' or type(db.statics) ~= 'table' then return nil end
    local realm = OldKraken.Database and OldKraken.Database.GetRealmScope and OldKraken.Database:GetRealmScope()
    if not validText(realm, 1, 128) then return nil end
    local guild = type(GetGuildInfo) == 'function' and GetGuildInfo('player') or nil
    if not validText(guild, 1, 128) then return nil end
    return realm .. '\001' .. guild
end

local function ensureStorage()
    local key = resolveScope()
    if not key then
        active, scopeKey, storage, identity = false, nil, nil, nil
        return false
    end
    local db = OldKraken.DB
    if type(db.statics.guilds) ~= 'table' then db.statics.guilds = {} end
    if type(db.statics.guilds[key]) ~= 'table' then db.statics.guilds[key] = {} end
    local bucket = db.statics.guilds[key]
    if type(bucket.items) ~= 'table' then bucket.items = {} end
    if type(bucket.tombstones) ~= 'table' then bucket.tombstones = {} end
    if type(bucket.myApps) ~= 'table' then bucket.myApps = {} end
    if type(bucket.inboxApps) ~= 'table' then bucket.inboxApps = {} end
    if type(bucket.appDecisions) ~= 'table' then bucket.appDecisions = {} end
    if type(bucket.announceCooldowns) ~= 'table' then bucket.announceCooldowns = {} end
    if type(bucket.freeAgents) ~= 'table' then bucket.freeAgents = {} end
    if type(bucket.freeAgentTombstones) ~= 'table' then bucket.freeAgentTombstones = {} end
    if type(bucket.myFaInvites) ~= 'table' then bucket.myFaInvites = {} end
    if type(bucket.sentFaInvites) ~= 'table' then bucket.sentFaInvites = {} end
    if scopeKey ~= key then
        pendingStaticRelays = {}
        recentStaticRelayAt = {}
        pendingUnknownSyncSenders = {}
        recentFaRelayAt = {}
    end
    active = true
    scopeKey = key
    storage = bucket
    identity = playerIdentity()
    return true
end

local function isValidTime(t)
    if type(t) ~= 'string' then return false end
    local h, m = t:match('^(%d%d):(%d%d)$')
    if not h then return false end
    h, m = tonumber(h), tonumber(m)
    return h >= 0 and h <= 23 and m >= 0 and m <= 59
end

local function normalizeDays(days)
    if type(days) ~= 'table' then return {} end
    local seen, out = {}, {}
    for _, d in ipairs(days) do
        if DAY_INDEX[d] and not seen[d] then
            seen[d] = true
        end
    end
    for _, d in ipairs(DAYS_ORDER) do
        if seen[d] then out[#out + 1] = d end
    end
    return out
end

local function encodeDaysBits(days)
    local seen = {}
    if type(days) == 'table' then
        for _, d in ipairs(days) do seen[d] = true end
    end
    local bits = {}
    for i = 1, #DAYS_ORDER do
        bits[i] = seen[DAYS_ORDER[i]] and '1' or '0'
    end
    return table.concat(bits)
end

local function decodeDaysBits(bits)
    if type(bits) ~= 'string' or #bits ~= #DAYS_ORDER then return nil end
    local out = {}
    for i = 1, #DAYS_ORDER do
        local ch = bits:sub(i, i)
        if ch == '1' then
            out[#out + 1] = DAYS_ORDER[i]
        elseif ch ~= '0' then
            return nil
        end
    end
    return out
end

local function normalizeNeeds(needs, size)
    local t = math.max(0, math.floor(tonumber(needs and needs.T) or 0))
    local h = math.max(0, math.floor(tonumber(needs and needs.H) or 0))
    local d = math.max(0, math.floor(tonumber(needs and needs.D) or 0))
    if t + h + d > size then
        local rem = size
        t = math.min(t, rem); rem = rem - t
        h = math.min(h, rem); rem = rem - h
        d = math.min(d, rem)
    end
    return { T = t, H = h, D = d }
end

local function validateRoster(roster)
    if roster == nil then return 0 end
    if type(roster) ~= 'table' then return nil, 'invalid_roster' end
    local count = 0
    for k in pairs(roster) do
        if type(k) ~= 'number' or k < 1 or math.floor(k) ~= k then
            return nil, 'invalid_roster'
        end
        count = count + 1
    end
    if count > MAX_WRITER_ROSTER then return nil, 'too_large' end
    for i = 1, count do
        local m = roster[i]
        if type(m) ~= 'table' or not validText(m.name, 1, 64) or not VALID_ROLES[m.role] then
            return nil, 'invalid_roster'
        end
        if m.classFile ~= nil and not validText(m.classFile, 1, 24) then
            return nil, 'invalid_roster'
        end
    end
    return count
end

local function cloneRoster(roster)
    local count, err = validateRoster(roster)
    if not count then return nil, err end
    local out = {}
    for i = 1, count do
        local m = roster[i]
        out[i] = {
            name = m.name,
            classFile = m.classFile or 'WARRIOR',
            role = m.role,
            reserve = m.reserve == true and true or nil,
        }
    end
    return out
end

local function cloneStaticForCandidate(s, now)
    local roster, rosterErr = cloneRoster(s.roster)
    if not roster then return nil, rosterErr end
    local needs = {}
    if type(s.needs) == 'table' then
        for k, v in pairs(s.needs) do needs[k] = v end
    else
        needs = { T = 0, H = 0, D = 0 }
    end
    return {
        id = s.id,
        name = s.name,
        rl = s.rl,
        size = s.size,
        style = s.style,
        loot = s.loot,
        days = s.days,
        timeStart = s.timeStart,
        timeEnd = s.timeEnd,
        open = s.open,
        needs = needs,
        desc = s.desc,
        roster = roster,
        rev = (s.rev or 1) + 1,
        updatedAt = now,
    }
end

local function encodeStatic(s)
    if type(s) ~= 'table' then return nil, 'invalid' end
    local roster = s.roster
    local count, err = validateRoster(roster)
    if not count then return nil, err end
    local fields = {
        s.id,
        s.name,
        s.rl,
        tostring(s.size),
        s.style,
        s.loot,
        encodeDaysBits(s.days),
        s.timeStart,
        s.timeEnd,
        s.open and '1' or '0',
        tostring(s.needs and s.needs.T or 0),
        tostring(s.needs and s.needs.H or 0),
        tostring(s.needs and s.needs.D or 0),
        s.desc or '',
        tostring(s.rev or 1),
        tostring(s.updatedAt or 0),
        tostring(count),
    }
    local reserveBits = {}
    for i = 1, count do
        local m = roster[i]
        fields[#fields + 1] = m.name
        fields[#fields + 1] = CLASS_TO_CODE[m.classFile] or m.classFile or 'WR'
        fields[#fields + 1] = m.role
        reserveBits[i] = (m.reserve == true) and '1' or '0'
    end
    fields[#fields + 1] = table.concat(reserveBits)
    local payload = codec._pack(fields)
    if #payload > 2560 then return nil, 'too_large' end
    return payload
end

local function decodeStatic(payload)
    local fields = codec._unpackFields(payload, 1280)
    if not fields or #fields < 17 then return nil end
    local id, name, rl = fields[1], fields[2], fields[3]
    local size = tonumber(fields[4])
    local style, loot = fields[5], fields[6]
    local days = decodeDaysBits(fields[7])
    local timeStart, timeEnd = fields[8], fields[9]
    local open = fields[10] == '1'
    local nT, nH, nD = tonumber(fields[11]), tonumber(fields[12]), tonumber(fields[13])
    local desc = fields[14]
    local rev = tonumber(fields[15])
    local updatedAt = tonumber(fields[16])
    local rosterCount = tonumber(fields[17])

    if not validText(id, 1, 32) or not id:match('^[%w%-_]+$') then return nil end
    if not validText(name, 1, MAX_NAME_BYTES) then return nil end
    if not validText(rl, 1, 64) then return nil end
    if not VALID_SIZES[size] then return nil end
    if not VALID_STYLES[style] then return nil end
    if not validText(loot, 1, MAX_LOOT_BYTES) then return nil end
    if not days or #days == 0 then return nil end
    if not isValidTime(timeStart) or not isValidTime(timeEnd) then return nil end
    if fields[10] ~= '0' and fields[10] ~= '1' then return nil end
    if not nT or not nH or not nD or nT < 0 or nH < 0 or nD < 0 or (nT + nH + nD) > size then return nil end
    if type(desc) ~= 'string' or #desc > MAX_DESC_BYTES or desc:find('[%z\1-\31\127]') then return nil end
    if not rev or rev < 1 or math.floor(rev) ~= rev then return nil end
    if not updatedAt or updatedAt < 0 then return nil end
    if not rosterCount or rosterCount < 0 or math.floor(rosterCount) ~= rosterCount then return nil end

    local legacyCount = 17 + rosterCount * 3
    local modernCount = 18 + rosterCount * 3
    if #fields ~= legacyCount and #fields ~= modernCount then return nil end
    local isLegacy = (#fields == legacyCount)

    local reserveBits = nil
    if not isLegacy then
        reserveBits = fields[modernCount]
        if type(reserveBits) ~= 'string' or #reserveBits ~= rosterCount then return nil end
    end

    local roster = {}
    for i = 1, rosterCount do
        local base = 17 + (i - 1) * 3
        local mName, mClass, mRole = fields[base + 1], fields[base + 2], fields[base + 3]
        if not validText(mName, 1, 64) or not validText(mClass, 1, 24) or not VALID_ROLES[mRole] then
            return nil
        end
        local isReserve = false
        if reserveBits then
            local ch = reserveBits:sub(i, i)
            if ch ~= '0' and ch ~= '1' then return nil end
            isReserve = (ch == '1')
        end
        roster[i] = {
            name = mName,
            classFile = CODE_TO_CLASS[mClass] or mClass,
            role = mRole,
            reserve = isReserve and true or nil,
        }
    end

    return {
        id = id,
        name = name,
        rl = rl,
        size = size,
        style = style,
        loot = loot,
        days = days,
        timeStart = timeStart,
        timeEnd = timeEnd,
        open = open,
        needs = { T = nT, H = nH, D = nD },
        desc = desc,
        roster = roster,
        rev = rev,
        updatedAt = updatedAt,
    }, isLegacy
end

Statics._encodeStatic = encodeStatic
Statics._decodeStatic = decodeStatic

local function countItems(tbl)
    local n = 0
    for _ in pairs(tbl) do n = n + 1 end
    return n
end

local function buildOnlineLookup()
    local lookup = { mode = 'fallback', byName = {}, byFull = {}, noRealm = {}, roster = nil }
    if type(GetNumGuildMembers) == 'function' and type(GetGuildRosterInfo) == 'function' then
        local ok, total = pcall(GetNumGuildMembers)
        if ok and type(total) == 'number' and total > 0 then
            lookup.mode = 'guild'
            local byName, byFull, noRealm = lookup.byName, lookup.byFull, lookup.noRealm
            for i = 1, total do
                local success, member, _, _, _, _, _, _, _, isOnline = pcall(GetGuildRosterInfo, i)
                if success and not isSecret(member) and type(member) == 'string' then
                    local memberName, memberRealm = member:match('^([^%s%-]+)[%s%-](.+)$')
                    memberName = memberName or member
                    if memberRealm then memberRealm = memberRealm:gsub('%-', ' ') end
                    local online = not isSecret(isOnline) and isOnline == true
                    local entry = byName[memberName]
                    if entry then
                        entry.count = entry.count + 1
                        entry.online = online
                    else
                        byName[memberName] = { count = 1, online = online }
                    end
                    if memberRealm then
                        local fullKey = memberName .. '\001' .. memberRealm
                        local fEntry = byFull[fullKey]
                        if fEntry then
                            fEntry.count = fEntry.count + 1
                            fEntry.online = online
                        else
                            byFull[fullKey] = { count = 1, online = online }
                        end
                    else
                        local nEntry = noRealm[memberName]
                        if nEntry then
                            nEntry.count = nEntry.count + 1
                            nEntry.online = online
                        else
                            noRealm[memberName] = { count = 1, online = online }
                        end
                    end
                end
            end
            return lookup
        end
    end
    if OldKraken.Roster and type(OldKraken.Roster.members) == 'table' then
        local roster = {}
        for _, m in ipairs(OldKraken.Roster.members) do
            if m.name and roster[m.name] == nil then
                roster[m.name] = (m.online == true)
            end
        end
        lookup.roster = roster
    end
    return lookup
end

local function isMemberOnline(name, lookup)
    if type(name) ~= 'string' or name == '' then return false end
    if identity and name == identity then return true end
    if lookup then
        if lookup.mode == 'guild' then
            local wantedName, wantedRealm = name:match('^([^%s%-]+)[%s%-](.+)$')
            wantedName = wantedName or name
            if wantedRealm then wantedRealm = wantedRealm:gsub('%-', ' ') end
            if not wantedRealm then
                local entry = lookup.byName[wantedName]
                return entry ~= nil and entry.count == 1 and entry.online
            end
            local fEntry = lookup.byFull[wantedName .. '\001' .. wantedRealm]
            local nEntry = lookup.noRealm[wantedName]
            local matches = (fEntry and fEntry.count or 0) + (nEntry and nEntry.count or 0)
            if matches ~= 1 then return false end
            if fEntry and fEntry.count == 1 then return fEntry.online end
            return nEntry ~= nil and nEntry.online
        end
        if lookup.roster then
            local r = lookup.roster[name]
            if r ~= nil then return r end
        end
        if comm and type(comm.HasRosterAddon) == 'function' and comm:HasRosterAddon(name) then
            return true
        end
        return false
    end
    if type(GetNumGuildMembers)=='function' and type(GetGuildRosterInfo)=='function' then
        local ok,total=pcall(GetNumGuildMembers)
        if ok and type(total)=='number' and total>0 then
            local wantedName,wantedRealm=name:match('^([^%s%-]+)[%s%-](.+)$')
            wantedName=wantedName or name
            if wantedRealm then wantedRealm=wantedRealm:gsub('%-',' ') end
            local matches,online=0,false
            for i=1,total do
                local success,member,_,_,_,_,_,_,_,isOnline=pcall(GetGuildRosterInfo,i)
                if success and not isSecret(member) and type(member)=='string' then
                    local memberName,memberRealm=member:match('^([^%s%-]+)[%s%-](.+)$')
                    memberName=memberName or member
                    if memberRealm then memberRealm=memberRealm:gsub('%-',' ') end
                    if memberName==wantedName and (not wantedRealm or not memberRealm or wantedRealm==memberRealm) then
                        matches=matches+1
                        online=not isSecret(isOnline) and isOnline==true
                    end
                end
            end
            if matches==1 then return online end
            return false
        end
    end
    if OldKraken.Roster and type(OldKraken.Roster.members) == 'table' then
        for _, m in ipairs(OldKraken.Roster.members) do
            if m.name == name then return m.online == true end
        end
    end
    if comm and type(comm.HasRosterAddon) == 'function' and comm:HasRosterAddon(name) then
        return true
    end
    return false
end

function Statics:IsPlayerOnline(name)
    return isMemberOnline(name)
end

function Statics:GetPlayerIdentity()
    if not identity then identity = playerIdentity() end
    return identity
end

local function makeId(prefix)
    seq = (seq + 1) % 100000
    return string.format('%s%x%02x', prefix or 'st', nowTime() % 0xFFFFFF, seq % 256)
end

local function fireChanged(eventName, ...)
    if type(OldKraken.Fire) == 'function' then
        OldKraken:Fire('GUILD_STATICS_CHANGED')
        if eventName then OldKraken:Fire(eventName, ...) end
    end
end

local function pruneTombstones(now)
    if not storage then return end
    for id, t in pairs(storage.tombstones) do
        if type(t) ~= 'table' or (now - (t.deletedAt or 0)) > TOMBSTONE_TTL then
            storage.tombstones[id] = nil
        end
    end
end

local function markRemovedFromRoster(staticId, staticName, memberName, updatedAt)
    if not storage or not staticId or not memberName then return end
    local myApp = storage.myApps[staticId .. '\001' .. memberName]
    if myApp and myApp.status == 'accepted' then
        myApp.status = 'removed'
        myApp.updatedAt = updatedAt or nowTime()
        chatInfo(string.format(T('Вас виключено зі складу статика «%s» (%s).'), staticName or staticId, memberName))
    end
end

function Statics:GetEffectiveMinProtocolVersion()
    if self.PROTOCOL_ENFORCEMENT_ENABLED ~= true then return nil end
    local minVer = nil
    if type(self.MIN_PROTOCOL_VERSION) == 'string' and self.MIN_PROTOCOL_VERSION ~= '' then
        if comm and type(comm.CompareVersions) == 'function' and comm:CompareVersions(self.MIN_PROTOCOL_VERSION, self.MIN_PROTOCOL_VERSION) == 0 then
            minVer = self.MIN_PROTOCOL_VERSION
        end
    end
    if self.USE_GLOBAL_GATE_FLOOR == true and comm and type(comm.GetCompatibilityGateState) == 'function' then
        local gate = comm:GetCompatibilityGateState()
        if type(gate) == 'table' and type(gate.minVersion) == 'string' and gate.minVersion ~= '' then
            if not minVer or (type(comm.CompareVersions) == 'function' and comm:CompareVersions(gate.minVersion, minVer) == 1) then
                minVer = gate.minVersion
            end
        end
    end
    return minVer
end

function Statics._GetPendingUnknownSyncSenders()
    return pendingUnknownSyncSenders
end

local function isStaticIngressAllowed(sender)
    local minVer = Statics:GetEffectiveMinProtocolVersion()
    if not minVer then return true end
    if identity and sender == identity then return true end
    local senderVer = comm and type(comm.GetRosterVersion) == 'function' and comm:GetRosterVersion(sender) or nil
    if type(senderVer) ~= 'string' or senderVer == '' then
        if type(sender) == 'string' and sender ~= '' then
            pendingUnknownSyncSenders[sender] = true
            if comm and type(comm.RequestRosterPresence) == 'function' then
                comm:RequestRosterPresence()
            end
        end
        return false, 'unknown_version'
    end
    local cmp = comm and type(comm.CompareVersions) == 'function' and comm:CompareVersions(senderVer, minVer) or nil
    if cmp == nil then return false, 'invalid_version' end
    if cmp == -1 then return false, 'old_version' end
    return true
end

local function preserveLegacyReserve(newStatic, existingStatic)
    if not newStatic or not existingStatic or type(existingStatic.roster) ~= 'table' then return end
    local existingReserve = {}
    for _, m in ipairs(existingStatic.roster) do
        if m.name and m.reserve == true then
            existingReserve[m.name] = true
        end
    end
    if not next(existingReserve) then return end
    for _, m in ipairs(newStatic.roster or {}) do
        if existingReserve[m.name] then
            m.reserve = true
        end
    end
end

local function applyIncomingStatic(sender, payload)
    if not ensureStorage() then return end
    if not isStaticIngressAllowed(sender) then return end
    local s, isLegacy = decodeStatic(payload)
    if not s or sender ~= s.rl then return end
    local tomb = storage.tombstones[s.id]
    if tomb and s.rev <= (tomb.rev or 0) then return end
    local existing = storage.items[s.id]
    pendingStaticRelays[s.id] = nil
    if existing and not existing.relayed then
        if existing.rl ~= sender then return end
        if s.rev < existing.rev then return end
        if s.rev == existing.rev and s.updatedAt <= (existing.updatedAt or 0) then return end
    elseif not existing and countItems(storage.items) >= MAX_STATICS then
        return
    end
    if isLegacy and existing then
        preserveLegacyReserve(s, existing)
    end
    if tomb and s.rev > (tomb.rev or 0) then
        storage.tombstones[s.id] = nil
    end
    local wasInRoster = {}
    if existing and not existing.relayed and type(existing.roster) == 'table' then
        for _, m in ipairs(existing.roster) do
            if m.name then wasInRoster[m.name] = true end
        end
    end
    storage.items[s.id] = s
    for _, inv in pairs(storage.myFaInvites) do
        if inv.staticId == s.id and inv.status == 'accepted' and not inv.reserve and Statics:IsInRoster(s.id, inv.targetName) then
            local fa = storage.freeAgents[inv.targetName]
            if fa and Statics:IsSameAltGroup(identity, fa.owner or fa.name) then
                Statics:RemoveFreeAgent(inv.targetName)
            end
        end
    end
    local legacyRosterCapped = #(s.roster or {}) == 40
    for _, myApp in pairs(storage.myApps) do
        if myApp.staticId == s.id and myApp.status == 'accepted' and not Statics:IsInRoster(s.id, myApp.applicant) then
            if wasInRoster[myApp.applicant] or not legacyRosterCapped then
                markRemovedFromRoster(s.id, s.name, myApp.applicant, s.updatedAt)
            end
        end
    end
    fireChanged()
end

local function applyRelayedStatic(sender, payload)
    if not ensureStorage() then return end
    if not isStaticIngressAllowed(sender) then return end
    local s, isLegacy = decodeStatic(payload)
    if not s or type(sender) ~= 'string' or sender == '' or sender == s.rl then return end
    pendingStaticRelays[s.id] = nil
    recentStaticRelayAt[s.id] = { rev = s.rev, at = type(GetTime) == 'function' and GetTime() or nowTime() }
    if storage.tombstones[s.id] then return end
    local existing = storage.items[s.id]
    if identity and s.rl == identity then
        if existing or countItems(storage.items) >= MAX_STATICS then return end
        storage.items[s.id] = s
        fireChanged()
        return
    end
    if existing then
        if not existing.relayed then return end
        if existing.rl ~= s.rl or s.rev < existing.rev then return end
        if s.rev == existing.rev and s.updatedAt <= (existing.updatedAt or 0) then return end
        if isLegacy then preserveLegacyReserve(s, existing) end
    elseif countItems(storage.items) >= MAX_STATICS then return end
    s.relayed = true
    storage.items[s.id] = s
    fireChanged()
end

local function clearStaticApps(staticId, notifyPlayer)
    if not storage then return end
    for appId, app in pairs(storage.inboxApps) do
        if app.staticId == staticId then storage.inboxApps[appId] = nil end
    end
    for key, app in pairs(storage.myApps) do
        if app.staticId == staticId then
            if notifyPlayer and (app.status == 'pending' or app.status == 'accepted') then
                chatInfo(string.format(T('Статик «%s» видалено (%s).'), app.staticName or staticId, app.applicant or ''))
            end
            storage.myApps[key] = nil
        end
    end
end

local function applyIncomingDelete(sender, payload)
    if not ensureStorage() then return end
    if not isStaticIngressAllowed(sender) then return end
    local fields = codec._unpackFields(payload, 4)
    if not fields or #fields ~= 4 then return end
    local id, rl = fields[1], fields[2]
    local rev, deletedAt = tonumber(fields[3]), tonumber(fields[4])
    if not validText(id, 1, 32) or not validText(rl, 1, 64) or sender ~= rl then return end
    if not rev or rev < 1 or not deletedAt or deletedAt < 0 then return end
    local tomb = storage.tombstones[id]
    if tomb and rev <= (tomb.rev or 0) then return end
    local existing = storage.items[id]
    if existing then
        if existing.rl ~= sender or (not existing.relayed and rev <= existing.rev) then return end
        storage.items[id] = nil
    end
    pendingStaticRelays[id] = nil
    storage.tombstones[id] = { rev = rev, deletedAt = deletedAt, rl = rl }
    clearStaticApps(id, true)
    fireChanged()
end

local function applyIncomingQuery()
    if not ensureStorage() or not comm then return end
    local now = type(GetTime) == 'function' and GetTime() or nowTime()
    if (now - lastSyncReplyAt) < 30 then return end
    if #(comm.queue or {}) > 8 then return end
    lastSyncReplyAt = now
    for _, s in pairs(storage.items) do
        if s.rl == identity then
            local p = encodeStatic(s)
            if p then comm:SendProtocol('STSYNC', p) end
        elseif not s.relayed and C_Timer and type(C_Timer.After) == 'function' and not pendingStaticRelays[s.id] then
            local rec = recentStaticRelayAt[s.id]
            if not rec or rec.rev < (s.rev or 0) or (now - rec.at) >= RELAY_RECENT_WINDOW then
                local id, rev, currentScope = s.id, s.rev, scopeKey
                pendingStaticRelays[id] = rev
                local attempts = 0
                local function relay()
                    if pendingStaticRelays[id] ~= rev then return end
                    if not ensureStorage() or scopeKey ~= currentScope then pendingStaticRelays[id] = nil; return end
                    local current = storage.items[id]
                    if not current or current.relayed or current.rev ~= rev or storage.tombstones[id] then pendingStaticRelays[id] = nil; return end
                    local p = encodeStatic(current)
                    if not p then pendingStaticRelays[id] = nil; return end
                    if #(comm.queue or {}) <= 8 and comm:SendProtocol('STRELAY', p) then pendingStaticRelays[id] = nil; return end
                    attempts = attempts + 1
                    if attempts < 6 then C_Timer.After(3, relay) else pendingStaticRelays[id] = nil end
                end
                C_Timer.After(2 + math.random() * 18, relay)
            end
        end
    end
    local serverNow = nowTime()
    pruneTombstones(serverNow)
    for id, t in pairs(storage.tombstones) do
        if t.rl == identity and (serverNow - (t.deletedAt or 0)) <= TOMBSTONE_TTL then
            local p = codec._pack({ id, t.rl, tostring(t.rev or 1), tostring(t.deletedAt or 0) })
            comm:SendProtocol('STDEL', p)
        end
    end
    if Statics._syncMyFreeAgents then
        Statics._syncMyFreeAgents(serverNow)
    end
end

local function findInboxApp(staticId, applicant)
    if not storage then return nil, nil end
    for appId, app in pairs(storage.inboxApps) do
        if app.staticId == staticId and app.applicant == applicant and app.status == 'pending' then
            return appId, app
        end
    end
    return nil, nil
end

local function applyIncomingApplication(sender, payload)
    if not ensureStorage() then return end
    local fields = codec._unpackFields(payload, 9)
    if not fields or #fields ~= 9 then return end
    local appId, staticId, applicant, classFile, level, role, attendance, note, createdAt =
        fields[1], fields[2], fields[3], fields[4], tonumber(fields[5]), fields[6], fields[7], fields[8], tonumber(fields[9])
    if not validText(appId, 1, 32) or not validText(staticId, 1, 32) or not validText(applicant, 1, 64) then return end
    if not validText(classFile, 1, 24) or not level or level < 1 or level > 80 then return end
    if not VALID_ROLES[role] or not VALID_ATTENDANCE[attendance] then return end
    if type(note) ~= 'string' or #note > MAX_NOTE_BYTES or note:find('[%z\1-\31\127]') then return end
    if not createdAt or createdAt < 0 then return end

    local s = storage.items[staticId]
    if not s or s.rl ~= identity then return end

    local decision = storage.appDecisions[appId]
    if type(decision) == 'table' and decision.sentBy == sender and decision.staticId == staticId and decision.applicant == applicant then
        if comm and comm.ready then
            comm:SendProtocol('STRESP',codec._pack({appId,staticId,applicant,decision.status,tostring(decision.updatedAt)}),sender)
        end
        return
    end
    if not s.open then return end

    local prior = storage.inboxApps[appId]
    if prior and prior.sentBy == sender and prior.staticId == staticId and prior.applicant == applicant then return end

    local existingId = findInboxApp(staticId, applicant)
    if existingId then
        storage.inboxApps[existingId] = nil
    end

    storage.inboxApps[appId] = {
        id = appId,
        staticId = staticId,
        applicant = applicant,
        sentBy = sender,
        classFile = classFile,
        level = level,
        role = role,
        attendance = attendance,
        note = note,
        status = 'pending',
        createdAt = createdAt,
        updatedAt = createdAt,
    }
    chatInfo(string.format(T('Нова заявка у статик «%s» від %s.'), s.name, applicant))
    fireChanged('GUILD_STATICS_NEW_APP', appId)
end

local function applyIncomingApplicationIlvl(sender, payload)
    if not ensureStorage() then return end
    local fields = codec._unpackFields(payload, 4)
    if not fields or #fields ~= 4 then return end
    local appId, staticId, applicant, ilvl = fields[1], fields[2], fields[3], normalizeItemLevel(fields[4])
    if not validText(appId, 1, 32) or not validText(staticId, 1, 32) or not validText(applicant, 1, 64) or not ilvl then return end

    local s = storage.items[staticId]
    if not s or s.rl ~= identity then return end

    local app = storage.inboxApps[appId]
    if type(app) ~= 'table' or app.status ~= 'pending' then return end
    if app.staticId ~= staticId or app.applicant ~= applicant or app.sentBy ~= sender then return end

    if app.ilvl == ilvl then return end
    app.ilvl = ilvl
    fireChanged()
end

local function applyIncomingResponse(sender, payload)
    if not ensureStorage() then return end
    local fields = codec._unpackFields(payload, 5)
    if not fields or #fields ~= 5 then return end
    local appId, staticId, applicant, decision, updatedAt =
        fields[1], fields[2], fields[3], fields[4], tonumber(fields[5])
    if not validText(appId, 1, 32) or not validText(staticId, 1, 32) or not validText(applicant, 1, 64) then return end
    if decision ~= 'accepted' and decision ~= 'rejected' then return end
    if not updatedAt or updatedAt < 0 then return end

    local s = storage.items[staticId]
    if not s or sender ~= s.rl then return end
    if decision == 'accepted' and not isStaticIngressAllowed(sender) then return end

    local appKey = staticId .. '\001' .. applicant
    local myApp = storage.myApps[appKey]
    if myApp and myApp.id == appId then
        myApp.status = decision
        myApp.delivery = 'delivered'
        nextApplicationAttempt[appId] = nil
        myApp.updatedAt = updatedAt
        local label = decision == 'accepted' and T('Прийнято') or T('Відхилено')
        chatInfo(string.format(T('Заявка у статик «%s» (%s): %s.'), s.name, applicant, label))
        fireChanged()
    end
end

if comm and type(comm.RegisterHandler) == 'function' then
    comm:RegisterHandler('STNEW', function(sender, _, payload) applyIncomingStatic(sender, payload) end)
    comm:RegisterHandler('STUPD', function(sender, _, payload) applyIncomingStatic(sender, payload) end)
    comm:RegisterHandler('STSYNC', function(sender, _, payload) applyIncomingStatic(sender, payload) end)
    comm:RegisterHandler('STRELAY', function(sender, _, payload) applyRelayedStatic(sender, payload) end)
    comm:RegisterHandler('STDEL', function(sender, _, payload) applyIncomingDelete(sender, payload) end)
    comm:RegisterHandler('STQ', function() applyIncomingQuery() end)
    comm:RegisterHandler('STAPP', function(sender, _, payload) applyIncomingApplication(sender, payload) end)
    comm:RegisterHandler('STAPPILVL', function(sender, _, payload) applyIncomingApplicationIlvl(sender, payload) end)
    comm:RegisterHandler('STRESP', function(sender, _, payload) applyIncomingResponse(sender, payload) end)
    comm:RegisterHandler('STFA', function(sender, _, payload) if Statics._applyIncomingFreeAgent then Statics._applyIncomingFreeAgent(sender, payload, false) end end)
    comm:RegisterHandler('STFARELAY', function(sender, _, payload) if Statics._applyIncomingFreeAgent then Statics._applyIncomingFreeAgent(sender, payload, true) end end)
    comm:RegisterHandler('STFAILVL', function(sender, _, payload) if Statics._applyIncomingFreeAgentIlvl then Statics._applyIncomingFreeAgentIlvl(sender, payload) end end)
    comm:RegisterHandler('STFAINV', function(sender, _, payload) if Statics._applyIncomingFaInvite then Statics._applyIncomingFaInvite(sender, payload) end end)
    comm:RegisterHandler('STFAINVR', function(sender, _, payload) if Statics._applyIncomingFaInviteResponse then Statics._applyIncomingFaInviteResponse(sender, payload) end end)
end

if type(OldKraken.On) == 'function' then
    OldKraken:On('COMM_WHISPER_DROPPED', function(kind, target, _, dropID)
        if not ensureStorage() then return end
        if kind == 'STFAINV' then
            local changed = false
            local now = nowTime()
            for _, inv in pairs(storage.sentFaInvites) do
                if inv.status == 'pending' and ((dropID and inv.commId == dropID) or (not dropID and target and (inv.targetName == target or inv.targetOwner == target or Statics:IsSameAltGroup(inv.targetName, target) or Statics:IsSameAltGroup(inv.targetOwner, target)))) then
                    inv.status = 'waiting'
                    inv.commId = nil
                    nextFaInviteAttempt[inv.id] = now + 30
                    changed = true
                end
            end
            if changed then fireChanged() end
            return
        end
        if kind == 'STFAINVR' then
            local changed = false
            local now = nowTime()
            for _, inv in pairs(storage.myFaInvites) do
                if (inv.status == 'accepted' or inv.status == 'declined') and ((dropID and inv.commId == dropID) or (not dropID and target and inv.rl == target)) then
                    inv.status = 'pending'
                    inv.commId = nil
                    inv.updatedAt = now
                    changed = true
                end
            end
            if changed then
                chatInfo(T('Не вдалося доставити відповідь на запрошення (РЛ офлайн). Спробуйте ще раз.'))
                fireChanged()
            end
            return
        end
        if kind ~= 'STAPP' then return end
        local changed = false
        for key, app in pairs(storage.myApps) do
            if app.status == 'pending' and ((dropID and app.commId == dropID) or (not dropID and target and app.rl == target)) then
                app.delivery = 'waiting'
                app.queuedOffline = true
                app.origin = app.origin or identity
                app.commId = nil
                nextApplicationAttempt[app.id] = nowTime() + 30
                changed = true
            end
        end
        if changed then
            fireChanged()
        end
    end)

    OldKraken:On('INITIALIZED', function()
        if ensureStorage() then
            pruneTombstones(nowTime())
        end
    end)

    OldKraken:On('ROSTER_ADDON_CHANGED', function()
        if Statics.SendPendingFaInvites then
            Statics:SendPendingFaInvites()
        end
        if not ensureStorage() or not next(pendingUnknownSyncSenders) then return end
        local resolved = {}
        for sender in pairs(pendingUnknownSyncSenders) do
            local ver = comm and type(comm.GetRosterVersion) == 'function' and comm:GetRosterVersion(sender) or nil
            if type(ver) == 'string' and ver ~= '' then
                resolved[#resolved + 1] = sender
            end
        end
        if #resolved == 0 then return end
        if Statics:RequestSync(false) then
            for i = 1, #resolved do
                pendingUnknownSyncSenders[resolved[i]] = nil
            end
        end
    end)
end

function Statics:RequestSync(force)
    if not ensureStorage() or not comm or not comm.ready then return false end
    local now = type(GetTime) == 'function' and GetTime() or nowTime()
    if not force and (now - lastSyncQueryAt) < SYNC_THROTTLE then return false end
    if #(comm.queue or {}) > 8 then return false end
    lastSyncQueryAt = now
    return comm:SendProtocol('STQ', '')
end

function Statics:ListStatics()
    if not ensureStorage() then return {} end
    local out = {}
    for _, s in pairs(storage.items) do
        out[#out + 1] = s
    end
    table.sort(out, function(a, b)
        if a.open ~= b.open then return a.open end
        if (a.updatedAt or 0) ~= (b.updatedAt or 0) then
            return (a.updatedAt or 0) > (b.updatedAt or 0)
        end
        return a.name < b.name
    end)
    return out
end

function Statics:ListStaticsCached()
    if not active or type(storage) ~= 'table' or type(storage.items) ~= 'table' then return {} end
    local out = {}
    for _, s in pairs(storage.items) do
        if type(s) == 'table' then out[#out + 1] = s end
    end
    table.sort(out, function(a, b)
        if a.open ~= b.open then return a.open end
        if (a.updatedAt or 0) ~= (b.updatedAt or 0) then
            return (a.updatedAt or 0) > (b.updatedAt or 0)
        end
        return tostring(a.name or '') < tostring(b.name or '')
    end)
    return out
end

function Statics:GetStatic(id)
    if not ensureStorage() or type(id) ~= 'string' then return nil end
    return storage.items[id]
end

function Statics:GetInboxForStatic(staticId)
    if not ensureStorage() then return {} end
    local out = {}
    for _, app in pairs(storage.inboxApps) do
        if app.staticId == staticId and app.status == 'pending' then
            out[#out + 1] = app
        end
    end
    table.sort(out, function(a, b)
        return (a.createdAt or 0) > (b.createdAt or 0)
    end)
    return out
end

function Statics:GetPendingInboxCount(staticId)
    if not ensureStorage() then return 0 end
    local n = 0
    for _, app in pairs(storage.inboxApps) do
        if app.staticId == staticId and app.status == 'pending' then
            n = n + 1
        end
    end
    return n
end

function Statics:GetMyApplications()
    if not ensureStorage() then return {} end
    local out = {}
    for _, app in pairs(storage.myApps) do
        out[#out + 1] = app
    end
    table.sort(out, function(a, b)
        return (a.createdAt or 0) > (b.createdAt or 0)
    end)
    return out
end

function Statics:GetMyAppFor(staticId, charName)
    if not ensureStorage() or type(staticId) ~= 'string' or type(charName) ~= 'string' then return nil end
    return storage.myApps[staticId .. '\001' .. charName]
end

function Statics:IsInRoster(staticId, charName)
    local s = self:GetStatic(staticId)
    if not s or type(charName) ~= 'string' then return false end
    for _, m in ipairs(s.roster or {}) do
        if m.name == charName then return true end
    end
    return false
end

function Statics:GetRosterCounts(sOrId)
    local s = type(sOrId) == 'table' and sOrId or (type(sOrId) == 'string' and self:GetStatic(sOrId)) or nil
    if not s or type(s.roster) ~= 'table' then return 0, 0, 0 end
    local mainCount, reserveCount = 0, 0
    for _, m in ipairs(s.roster) do
        if m.reserve == true then
            reserveCount = reserveCount + 1
        else
            mainCount = mainCount + 1
        end
    end
    return mainCount, reserveCount, mainCount + reserveCount
end

function Statics:IsReserveMember(staticId, charName)
    local s = self:GetStatic(staticId)
    if not s or type(charName) ~= 'string' then return false end
    for _, m in ipairs(s.roster or {}) do
        if m.name == charName then return m.reserve == true end
    end
    return false
end

function Statics:SetRosterMemberReserve(staticId, memberName, inReserve)
    if not ensureStorage() or not identity then return false, 'unavailable' end
    local s = storage.items[staticId]
    if not s or s.rl ~= identity then return false, 'forbidden' end
    if type(memberName) ~= 'string' or memberName == '' then return false, 'invalid' end
    local targetIdx = nil
    for i, m in ipairs(s.roster or {}) do
        if m.name == memberName then
            targetIdx = i
            break
        end
    end
    if not targetIdx then return false, 'not_found' end
    local wantReserve = (inReserve == true)
    local wasReserve = (s.roster[targetIdx].reserve == true)
    if wasReserve == wantReserve then return true end
    if not wantReserve then
        local mainCount = self:GetRosterCounts(s)
        if mainCount >= (tonumber(s.size) or 20) then
            return false, 'main_full'
        end
    end
    local now = nowTime()
    local candidate, candidateErr = cloneStaticForCandidate(s, now)
    if not candidate then return false, candidateErr or 'invalid_roster' end
    local target = candidate.roster[targetIdx]
    target.reserve = wantReserve and true or nil
    local role = target.role
    if VALID_ROLES[role] then
        if wantReserve then
            local size = tonumber(candidate.size) or 20
            local otherSum = 0
            for _, k in ipairs({ 'T', 'H', 'D' }) do
                if k ~= role then otherSum = otherSum + (tonumber(candidate.needs[k]) or 0) end
            end
            local maxForThis = math.max(0, size - otherSum)
            candidate.needs[role] = math.min(maxForThis, (tonumber(candidate.needs[role]) or 0) + 1)
        else
            candidate.needs[role] = math.max(0, (tonumber(candidate.needs[role]) or 0) - 1)
        end
    end
    local payload, encErr = encodeStatic(candidate)
    if not payload then return false, encErr or 'too_large' end
    s.roster = candidate.roster
    s.needs = candidate.needs
    s.rev = candidate.rev
    s.updatedAt = candidate.updatedAt
    if comm and comm.ready then
        comm:SendProtocol('STUPD', payload)
    end
    fireChanged()
    return true
end

function Statics:SaveStatic(data)
    if not ensureStorage() or not identity then return nil, 'unavailable' end
    if type(data) ~= 'table' then return nil, 'invalid' end

    local isEdit = type(data.id) == 'string' and data.id ~= ''
    local existing = isEdit and storage.items[data.id] or nil
    if isEdit and (not existing or existing.rl ~= identity) then
        return nil, 'forbidden'
    end
    if not isEdit and countItems(storage.items) >= MAX_STATICS then
        return nil, 'capacity'
    end

    local name = sanitizeSingleLineUtf8(data.name, MAX_NAME_BYTES)
    local loot = sanitizeSingleLineUtf8(data.loot, MAX_LOOT_BYTES)
    local desc = sanitizeSingleLineUtf8(data.desc or '', MAX_DESC_BYTES)
    local size = tonumber(data.size)
    local style = data.style
    local days = normalizeDays(data.days)
    local timeStart = data.timeStart
    local timeEnd = data.timeEnd

    if name == '' then return nil, 'invalid_name' end
    if loot == '' then return nil, 'invalid_loot' end
    if not VALID_SIZES[size] then return nil, 'invalid_size' end
    if not VALID_STYLES[style] then return nil, 'invalid_style' end
    if #days == 0 then return nil, 'invalid_days' end
    if not isValidTime(timeStart) or not isValidTime(timeEnd) then return nil, 'invalid_time' end

    local roster, rosterErr = cloneRoster(existing and existing.roster or data.roster)
    if not roster then return nil, rosterErr end

    local needs = normalizeNeeds(data.needs, size)
    local now = nowTime()
    local s = {
        id = isEdit and existing.id or makeId('st'),
        name = name,
        rl = identity,
        size = size,
        style = style,
        loot = loot,
        days = days,
        timeStart = timeStart,
        timeEnd = timeEnd,
        open = data.open ~= false,
        needs = needs,
        desc = desc,
        roster = roster,
        rotations = existing and type(existing.rotations) == 'table' and existing.rotations or nil,
        rev = existing and ((existing.rev or 1) + 1) or 1,
        updatedAt = now,
    }

    local payload, encErr = encodeStatic(s)
    if not payload then return nil, encErr or 'too_large' end

    storage.items[s.id] = s
    storage.tombstones[s.id] = nil
    if comm and comm.ready then
        comm:SendProtocol(isEdit and 'STUPD' or 'STNEW', payload)
    end
    chatInfo(isEdit and string.format(T('Статик «%s» оновлено.'), s.name) or string.format(T('Статик «%s» створено.'), s.name))
    fireChanged()
    return s
end

function Statics:DeleteStatic(staticId)
    if not ensureStorage() or not identity then return false, 'unavailable' end
    local existing = storage.items[staticId]
    if not existing or existing.rl ~= identity then return false, 'forbidden' end
    local rev = (existing.rev or 1) + 1
    local now = nowTime()
    storage.items[staticId] = nil
    storage.tombstones[staticId] = { rev = rev, deletedAt = now, rl = identity }
    clearStaticApps(staticId, false)
    if comm and comm.ready then
        comm:SendProtocol('STDEL', codec._pack({ staticId, identity, tostring(rev), tostring(now) }))
    end
    chatInfo(string.format(T('Статик «%s» видалено.'), existing.name))
    fireChanged()
    return true
end

function Statics:RemoveRosterMember(staticId, memberName)
    if not ensureStorage() or not identity then return false, 'unavailable' end
    local s = storage.items[staticId]
    if not s or s.rl ~= identity then return false, 'forbidden' end
    local removeIdx = nil
    for i = #(s.roster or {}), 1, -1 do
        if s.roster[i].name == memberName then
            removeIdx = i
            break
        end
    end
    if not removeIdx then return false, 'not_found' end
    local now = nowTime()
    local candidate, candidateErr = cloneStaticForCandidate(s, now)
    if not candidate then return false, candidateErr or 'invalid_roster' end
    table.remove(candidate.roster, removeIdx)
    local payload, encErr = encodeStatic(candidate)
    if not payload then return false, encErr or 'too_large' end
    s.roster = candidate.roster
    s.rev = candidate.rev
    s.updatedAt = candidate.updatedAt
    for appId, app in pairs(storage.inboxApps) do
        if app.staticId == staticId and app.applicant == memberName and app.status == 'accepted' then
            storage.inboxApps[appId] = nil
        end
    end
    markRemovedFromRoster(staticId, s.name, memberName, now)
    if comm and comm.ready then
        comm:SendProtocol('STUPD', payload)
    end
    fireChanged()
    return true
end

local function getPlayerEquippedItemLevel(charName)
    if charName and identity and charName ~= identity then return nil end
    if type(GetAverageItemLevel) ~= 'function' then return nil end
    local ok, overall, equipped = pcall(GetAverageItemLevel)
    if not ok then return nil end
    return normalizeItemLevel(equipped) or normalizeItemLevel(overall)
end

local function sendPendingApplication(app)
    if not app or app.status ~= 'pending' or app.origin ~= identity or not comm or not comm.ready then return false end
    local s = storage.items[app.staticId]
    if not s or s.relayed or s.rl ~= app.rl or not isMemberOnline(s.rl) then return false end
    local payload = codec._pack({app.id, app.staticId, app.applicant, app.classFile,
        tostring(app.level), app.role, app.attendance, app.note or '', tostring(app.createdAt)})
    local ok, commId = comm:SendProtocol('STAPP', payload, s.rl)
    if ok then
        app.commId = commId
        app.delivery = 'sent'
        local ilvl = normalizeItemLevel(app.ilvl)
        if ilvl then
            comm:SendProtocol('STAPPILVL', codec._pack({app.id, app.staticId, app.applicant, tostring(ilvl)}), s.rl)
        end
    end
    return ok
end

local function retryPendingApplications()
    if not ensureStorage() then return end
    local now, needsSync = nowTime(), false
    for _, app in pairs(storage.myApps) do
        if app.status == 'pending' and app.queuedOffline and app.origin == identity then
            needsSync = true
            if now >= (nextApplicationAttempt[app.id] or 0) then
                nextApplicationAttempt[app.id] = now + 60
                if sendPendingApplication(app) then fireChanged() end
            end
        end
    end
    if needsSync and Statics.RequestSync then Statics:RequestSync(false) end
end

if C_Timer and type(C_Timer.NewTicker) == 'function' then
    C_Timer.NewTicker(15, retryPendingApplications)
end

function Statics:SubmitApplication(staticId, params)
    if not ensureStorage() or not identity then return false, 'unavailable' end
    local s = storage.items[staticId]
    if not s then return false, 'not_found' end
    if not s.open then return false, 'closed' end
    if type(params) ~= 'table' then return false, 'invalid' end

    local applicant = sanitizeSingleLineUtf8(params.applicant or identity, 64)
    local classFile = validText(params.classFile, 1, 24) and params.classFile or 'WARRIOR'
    local level = math.floor(tonumber(params.level) or 60)
    local role = params.role
    local attendance = params.attendance or 'full'
    local note = sanitizeSingleLineUtf8(params.note or '', MAX_NOTE_BYTES)

    if applicant == '' or not VALID_ROLES[role] or not VALID_ATTENDANCE[attendance] then
        return false, 'invalid'
    end
    if level < 1 or level > 80 then level = 60 end
    if self:IsInRoster(staticId, applicant) then return false, 'already_in_roster' end

    local appKey = staticId .. '\001' .. applicant
    local prev = storage.myApps[appKey]
    if prev and prev.status == 'pending' then return false, 'duplicate' end

    local now = nowTime()
    local appId = makeId('ap')
    local isSelf = (s.rl == identity)
    local ilvl = normalizeItemLevel(params.ilvl) or getPlayerEquippedItemLevel(applicant)

    local myApp = {
        id = appId,
        staticId = staticId,
        staticName = s.name,
        rl = s.rl,
        applicant = applicant,
        classFile = classFile,
        level = level,
        ilvl = ilvl,
        role = role,
        attendance = attendance,
        note = note,
        status = 'pending',
        createdAt = now,
        updatedAt = now,
    }

    if isSelf then
        storage.myApps[appKey] = myApp
        storage.inboxApps[appId] = {
            id = appId,
            staticId = staticId,
            applicant = applicant,
            sentBy = identity,
            classFile = classFile,
            level = level,
            ilvl = ilvl,
            role = role,
            attendance = attendance,
            note = note,
            status = 'pending',
            createdAt = now,
            updatedAt = now,
        }
        chatInfo(string.format(T('Заявку у власний статик «%s» (%s) подано.'), s.name, applicant))
        fireChanged('GUILD_STATICS_NEW_APP', appId)
        return true, appId
    end

    myApp.origin = identity
    myApp.queuedOffline = true
    myApp.delivery = 'waiting'
    storage.myApps[appKey] = myApp
    nextApplicationAttempt[appId] = now + 60
    if sendPendingApplication(myApp) then
        chatInfo(string.format(T('Заявку у статик «%s» (%s) надіслано РЛу %s.'), s.name, applicant, s.rl))
    else
        chatInfo(T('Заявку збережено; зайдіть цим персонажем, коли РЛ буде онлайн.'))
    end
    fireChanged()
    return true, appId
end

function Statics:WithdrawMyApplication(staticId, applicant)
    if not ensureStorage() then return false end
    local appKey = staticId .. '\001' .. applicant
    local myApp = storage.myApps[appKey]
    if not myApp or myApp.status ~= 'pending' then return false end
    storage.myApps[appKey] = nil
    if myApp.id and storage.inboxApps[myApp.id] then
        storage.inboxApps[myApp.id] = nil
    end
    fireChanged()
    return true
end

function Statics:DismissMyApplication(staticId, applicant)
    if not ensureStorage() then return false end
    local appKey = staticId .. '\001' .. applicant
    local myApp = storage.myApps[appKey]
    if not myApp or myApp.status == 'pending' then return false end
    storage.myApps[appKey] = nil
    fireChanged()
    return true
end

function Statics:DecideApplication(appId, decision)
    if not ensureStorage() or not identity then return false, 'unavailable' end
    if decision ~= 'accepted' and decision ~= 'rejected' then return false, 'invalid' end
    local app = storage.inboxApps[appId]
    if not app or app.status ~= 'pending' then return false, 'not_found' end
    local s = storage.items[app.staticId]
    if not s or s.rl ~= identity then return false, 'forbidden' end

    local now = nowTime()
    local spayload = nil
    local candidate = nil
    if decision == 'accepted' then
        local mainCount = self:GetRosterCounts(s)
        local isReserve = (app.attendance == 'reserve') or (mainCount >= (tonumber(s.size) or 20))
        local candidateErr
        candidate, candidateErr = cloneStaticForCandidate(s, now)
        if not candidate then return false, candidateErr or 'invalid_roster' end
        local addedToRoster = false
        if not self:IsInRoster(s.id, app.applicant) then
            candidate.roster[#candidate.roster + 1] = {
                name = app.applicant,
                classFile = app.classFile,
                role = app.role,
                reserve = isReserve and true or nil,
            }
            addedToRoster = true
        end
        if addedToRoster and not isReserve and (candidate.needs[app.role] or 0) > 0 then
            candidate.needs[app.role] = candidate.needs[app.role] - 1
        end
        local encErr
        spayload, encErr = encodeStatic(candidate)
        if not spayload then return false, encErr or 'too_large' end
    end

    app.status = decision
    app.updatedAt = now

    local decisions = storage.appDecisions
    local count,oldest,oldestTime = 0,nil,nil
    for k,prior in pairs(decisions) do
        if type(prior)~='table' or type(prior.updatedAt)~='number' or now-prior.updatedAt>604800 then decisions[k]=nil
        else
            count=count+1
            if not oldestTime or prior.updatedAt<oldestTime then oldest,oldestTime=k,prior.updatedAt end
        end
    end
    if count>=1000 and oldest then decisions[oldest]=nil end
    decisions[app.id]={sentBy=app.sentBy,staticId=app.staticId,applicant=app.applicant,status=decision,updatedAt=now}

    if candidate then
        s.roster = candidate.roster
        s.needs = candidate.needs
        s.rev = candidate.rev
        s.updatedAt = candidate.updatedAt
        if spayload and comm and comm.ready then
            comm:SendProtocol('STUPD', spayload)
        end
    end

    if app.sentBy == identity then
        local myApp = storage.myApps[app.staticId .. '\001' .. app.applicant]
        if myApp then
            myApp.status = decision
            myApp.updatedAt = now
        end
    elseif comm and comm.ready then
        local rpayload = codec._pack({ app.id, app.staticId, app.applicant, decision, tostring(now) })
        comm:SendProtocol('STRESP', rpayload, app.sentBy)
    end

    storage.inboxApps[appId] = nil
    fireChanged()
    return true
end

function Statics:GetAnnounceCooldownRemaining(staticId)
    if not ensureStorage() or type(staticId) ~= 'string' then return 0 end
    local lastAt = storage.announceCooldowns[staticId]
    if not lastAt then return 0 end
    return math.max(0, lastAt + ANNOUNCE_COOLDOWN - nowTime())
end

function Statics:AnnounceStatic(staticId)
    if not ensureStorage() or not identity then return false, 'unavailable' end
    local s = storage.items[staticId]
    if not s or s.rl ~= identity then return false, 'forbidden' end
    if not s.open then return false, 'closed' end
    if self:GetAnnounceCooldownRemaining(staticId) > 0 then return false, 'cooldown' end

    local mainCount = self:GetRosterCounts(s)
    local daysText = table.concat(s.days, '/')
    local totalNeed = (s.needs.T or 0) + (s.needs.H or 0) + (s.needs.D or 0)
    local slotsText
    if mainCount >= s.size or totalNeed == 0 then
        slotsText = T('набір у резерв')
    else
        local parts = {}
        if (s.needs.T or 0) > 0 then parts[#parts + 1] = T('Танк') .. ' ' .. s.needs.T end
        if (s.needs.H or 0) > 0 then parts[#parts + 1] = T('Лікар') .. ' ' .. s.needs.H end
        if (s.needs.D or 0) > 0 then parts[#parts + 1] = 'DPS ' .. s.needs.D end
        slotsText = table.concat(parts, ', ')
    end
    local msg = string.format('[Old Kraken] %s: %s · %s %s–%s · %s #%s — /okr',
        T('Статик'), s.name, daysText, s.timeStart, s.timeEnd, slotsText, s.id)

    local sendChat = (type(SendChatMessage) == 'function' and SendChatMessage)
        or (C_ChatInfo and type(C_ChatInfo.SendChatMessage) == 'function' and C_ChatInfo.SendChatMessage)
    if type(sendChat) ~= 'function' then return false, 'chat_unavailable' end

    sendChat(msg, 'GUILD')
    storage.announceCooldowns[staticId] = nowTime()
    fireChanged()
    return true
end

function Statics:Show(staticId)
    if OldKraken.UIHub and type(OldKraken.UIHub.ShowPage) == 'function' then
        local frame = OldKraken.UIHub:ShowPage('statics')
        if staticId and type(self.OpenStaticDetails) == 'function' then
            self:OpenStaticDetails(staticId)
        end
        return frame
    end
end

local inviteJob
local inviteFrame

local function monotonicTime()
    return type(GetTime) == 'function' and GetTime() or nowTime()
end

local function alreadyGrouped(name)
    return (type(UnitInRaid) == 'function' and UnitInRaid(name))
        or (type(UnitInParty) == 'function' and UnitInParty(name))
end

local function canLeadInvites()
    local size = type(GetNumGroupMembers) == 'function' and GetNumGroupMembers() or 0
    if not size or size == 0 then return true end
    if type(UnitIsGroupLeader) ~= 'function' then return true end
    return UnitIsGroupLeader('player') or (type(UnitIsGroupAssistant) == 'function' and UnitIsGroupAssistant('player'))
end

local function isInStaticRoster(s, name)
    if not s or type(s.roster) ~= 'table' or type(name) ~= 'string' or name == '' then return false end
    for _, m in ipairs(s.roster) do
        if m.name == name then return m.reserve ~= true end
    end
    return false
end

local function isInvitableMember(s, name, lookup)
    return isInStaticRoster(s, name)
        and identity ~= nil
        and name ~= identity
        and isMemberOnline(name, lookup)
        and not alreadyGrouped(name)
end

function Statics:HasInvitableMembers(staticId)
    if not ensureStorage() or not identity or type(staticId) ~= 'string' then return false end
    local s = storage.items[staticId]
    if not s or s.rl ~= identity or type(s.roster) ~= 'table' then return false end
    local lookup = buildOnlineLookup()
    for _, m in ipairs(s.roster) do
        if m.reserve ~= true and m.name and m.name ~= identity and isMemberOnline(m.name, lookup) and not alreadyGrouped(m.name) then
            return true
        end
    end
    return false
end

function Statics:GetInvitableMembers(staticId)
    local out = {}
    if not ensureStorage() or not identity or type(staticId) ~= 'string' then return out end
    local s = storage.items[staticId]
    if not s or s.rl ~= identity or type(s.roster) ~= 'table' then return out end
    local lookup = buildOnlineLookup()
    local seen = {}
    for _, m in ipairs(s.roster) do
        local name = m.name
        if m.reserve ~= true and name and not seen[name] and name ~= identity and isMemberOnline(name, lookup) and not alreadyGrouped(name) then
            seen[name] = true
            out[#out + 1] = name
        end
    end
    return out
end

local function hasRemainingInvitable(s, job, lookup)
    for i = job.index, #job.names do
        if isInvitableMember(s, job.names[i], lookup) then
            return true
        end
    end
    return false
end

function Statics:PumpInvites()
    local job = inviteJob
    if not job then return end
    if not ensureStorage() or not identity then
        inviteJob = nil
        return
    end
    local s = storage.items[job.staticId]
    if not s or s.rl ~= identity or monotonicTime() > job.expires then
        inviteJob = nil
        return
    end
    local lookup = buildOnlineLookup()
    if not hasRemainingInvitable(s, job, lookup) then
        inviteJob = nil
        return
    end
    if type(InCombatLockdown) == 'function' and InCombatLockdown() then
        return
    end
    if not canLeadInvites() then
        inviteJob = nil
        chatError(T('Old Kraken: для запрошень потрібні права лідера або помічника рейду.'))
        return
    end
    local inRaid = type(IsInRaid) == 'function' and IsInRaid()
    local count = type(GetNumGroupMembers) == 'function' and GetNumGroupMembers() or 0
    if not inRaid and count and count > 0 then
        local now = monotonicTime()
        if not job.convertAt or now - job.convertAt >= 5 then
            local convert = C_PartyInfo and C_PartyInfo.ConvertToRaid or ConvertToRaid
            if type(convert) ~= 'function' then
                inviteJob = nil
                chatError(T('Old Kraken: перетворіть групу на рейд вручну.'))
                return
            end
            local ok, result = pcall(convert)
            job.convertAt = now
            if not ok or result == false then
                inviteJob = nil
                chatError(T('Old Kraken: не вдалося перетворити групу на рейд.'))
            end
        end
        return
    end
    if inRaid and count >= 40 then
        inviteJob = nil
        return
    end
    if not inRaid and job.sentSolo >= 4 then
        return
    end
    while job.index <= #job.names do
        local name = job.names[job.index]
        job.index = job.index + 1
        if isInvitableMember(s, name, lookup) then
            local invite = C_PartyInfo and C_PartyInfo.InviteUnit or InviteUnit
            if type(invite) ~= 'function' then
                inviteJob = nil
                chatError(T('Old Kraken: API запрошень недоступний.'))
                return
            end
            local ok, result = pcall(invite, name)
            if not ok or result == false then
                job.failed = (job.failed or 0) + 1
                if not job.warnedFail then
                    job.warnedFail = true
                    chatError(T('Old Kraken: не вдалося надіслати запрошення в рейд.'))
                end
                if not hasRemainingInvitable(s, job, lookup) then
                    inviteJob = nil
                end
                return
            end
            if not inRaid then job.sentSolo = job.sentSolo + 1 end
            if not hasRemainingInvitable(s, job, lookup) then
                inviteJob = nil
            end
            return
        end
    end
    inviteJob = nil
end

function Statics:InviteAll(staticId)
    if not ensureStorage() or not identity or type(staticId) ~= 'string' then return false end
    local s = storage.items[staticId]
    if not s or s.rl ~= identity then return false end
    if not canLeadInvites() then
        chatError(T('Old Kraken: для запрошень потрібні права лідера або помічника рейду.'))
        return false
    end
    if inviteJob and monotonicTime() > inviteJob.expires then
        inviteJob = nil
    end
    if inviteJob and inviteJob.staticId ~= staticId then
        return false
    end
    if not inviteJob then
        inviteJob = { staticId = staticId, names = {}, seen = {}, index = 1, sentSolo = 0, expires = monotonicTime() + 300 }
    end
    local lookup = buildOnlineLookup()
    local added = 0
    for _, m in ipairs(s.roster or {}) do
        local name = m.name
        if name and isInvitableMember(s, name, lookup) and not inviteJob.seen[name] then
            inviteJob.names[#inviteJob.names + 1] = name
            inviteJob.seen[name] = true
            added = added + 1
        end
    end
    if #inviteJob.names == 0 then
        inviteJob = nil
        return false
    end
    self:PumpInvites()
    if inviteJob and inviteFrame and type(inviteFrame.Show) == 'function' then
        inviteFrame:Show()
    elseif not inviteJob and inviteFrame and type(inviteFrame.Hide) == 'function' then
        inviteFrame:Hide()
    end
    return added > 0
end

if type(CreateFrame) == 'function' then
    inviteFrame = CreateFrame('Frame')
    inviteFrame:RegisterEvent('GROUP_ROSTER_UPDATE')
    if type(inviteFrame.Hide) == 'function' then inviteFrame:Hide() end
    inviteFrame:SetScript('OnEvent', function()
        Statics:PumpInvites()
        if not inviteJob and type(inviteFrame.Hide) == 'function' then inviteFrame:Hide() end
    end)
    local inviteElapsed = 0
    inviteFrame:SetScript('OnUpdate', function(_, elapsed)
        if not inviteJob then
            inviteElapsed = 0
            if type(inviteFrame.Hide) == 'function' then inviteFrame:Hide() end
            return
        end
        inviteElapsed = inviteElapsed + (elapsed or 0)
        if inviteElapsed >= 0.8 then
            inviteElapsed = 0
            Statics:PumpInvites()
            if not inviteJob and type(inviteFrame.Hide) == 'function' then inviteFrame:Hide() end
        end
    end)
end


-- Free Agents (v1 prototype)
local MAX_FREE_AGENTS = 100
local FREE_AGENT_TTL = 1209600 -- 14 days
local INVITE_TTL = 604800 -- 7 days

local function encodeRolesBits(roles)
    local map = {}
    if type(roles) == 'table' then
        for _, r in ipairs(roles) do
            if VALID_ROLES[r] then map[r] = true end
        end
    end
    return (map.T and '1' or '0') .. (map.H and '1' or '0') .. (map.D and '1' or '0')
end

local function decodeRolesBits(bits)
    if type(bits) ~= 'string' or #bits ~= 3 then return nil end
    local out = {}
    local order = { 'T', 'H', 'D' }
    for i = 1, 3 do
        local ch = bits:sub(i, i)
        if ch ~= '0' and ch ~= '1' then return nil end
        if ch == '1' then out[#out + 1] = order[i] end
    end
    return #out > 0 and out or nil
end

local function normalizeRoles(roles)
    if type(roles) ~= 'table' then return {} end
    local seen, out = {}, {}
    for _, r in ipairs(roles) do
        if VALID_ROLES[r] and not seen[r] then
            seen[r] = true
            out[#out + 1] = r
        end
    end
    return out
end

local function encodeFreeAgent(fa, activeFlag)
    if type(fa) ~= 'table' then return nil end
    local fields = {
        fa.name,
        fa.owner or fa.name,
        CLASS_TO_CODE[fa.classFile] or fa.classFile or 'WR',
        tostring(fa.level or 60),
        encodeRolesBits(fa.roles),
        encodeDaysBits(fa.days),
        fa.timeStart or '19:00',
        fa.timeEnd or '23:00',
        fa.style or 'progress',
        fa.note or '',
        tostring(fa.rev or 1),
        tostring(fa.updatedAt or 0),
        activeFlag and '1' or '0',
    }
    local payload = codec._pack(fields)
    if not payload or #payload > 2560 then return nil end
    return payload
end

local function decodeFreeAgent(payload)
    local fields = codec._unpackFields(payload, 13)
    if not fields or #fields ~= 13 then return nil end
    local name, owner, cls, lvl = fields[1], fields[2], fields[3], tonumber(fields[4])
    local roles = decodeRolesBits(fields[5])
    local days = decodeDaysBits(fields[6])
    local timeStart, timeEnd, style, note = fields[7], fields[8], fields[9], fields[10]
    local rev, updatedAt = tonumber(fields[11]), tonumber(fields[12])
    local activeFlag = fields[13]
    if not validText(name, 1, 64) or not validText(owner, 1, 64) or not validText(cls, 1, 24) then return nil end
    if not lvl or lvl < 1 or lvl > 80 then return nil end
    if not roles or not days or #days == 0 then return nil end
    if not isValidTime(timeStart) or not isValidTime(timeEnd) then return nil end
    if not VALID_STYLES[style] then return nil end
    if type(note) ~= 'string' or #note > MAX_NOTE_BYTES or note:find('[%z\1-\31\127]') then return nil end
    if not rev or rev < 1 or math.floor(rev) ~= rev then return nil end
    if not updatedAt or updatedAt < 0 then return nil end
    if activeFlag ~= '0' and activeFlag ~= '1' then return nil end
    return {
        name = name,
        owner = owner,
        classFile = CODE_TO_CLASS[cls] or cls,
        level = lvl,
        roles = roles,
        days = days,
        timeStart = timeStart,
        timeEnd = timeEnd,
        style = style,
        note = note,
        rev = rev,
        updatedAt = updatedAt,
    }, (activeFlag == '1')
end

local function sendFreeAgentIlvl(fa)
    if not comm or not comm.ready or type(fa) ~= 'table' then return end
    local ilvl = normalizeItemLevel(fa.ilvl)
    if not ilvl then return end
    if not validText(fa.name, 1, 64) or not validText(fa.owner, 1, 64) then return end
    local rev = tonumber(fa.rev)
    if not rev or rev < 1 or math.floor(rev) ~= rev then return end
    local payload = codec._pack({ fa.name, fa.owner, tostring(rev), tostring(ilvl) })
    if payload and #payload <= 2560 then
        comm:SendProtocol('STFAILVL', payload)
    end
end

local function pruneFreeAgents(now)
    if not storage then return end
    for name, fa in pairs(storage.freeAgents) do
        if type(fa) ~= 'table' or (now - (fa.updatedAt or 0)) > FREE_AGENT_TTL then
            storage.freeAgents[name] = nil
        end
    end
    for name, t in pairs(storage.freeAgentTombstones) do
        if type(t) ~= 'table' or (now - (t.deletedAt or 0)) > FREE_AGENT_TTL then
            storage.freeAgentTombstones[name] = nil
        end
    end
    for id, inv in pairs(storage.myFaInvites) do
        if type(inv) ~= 'table' or (now - (inv.updatedAt or 0)) > INVITE_TTL then
            storage.myFaInvites[id] = nil
        end
    end
    for id, inv in pairs(storage.sentFaInvites) do
        if type(inv) ~= 'table' or (now - (inv.updatedAt or 0)) > INVITE_TTL then
            storage.sentFaInvites[id] = nil
        end
    end
end

local function isOwnFreeAgent(fa)
    if not identity or type(fa) ~= 'table' then return false end
    return Statics:IsSameAltGroup(identity, fa.owner) or Statics:IsSameAltGroup(identity, fa.name)
end

function Statics._syncMyFreeAgents(now)
    if not ensureStorage() or not comm or not comm.ready then return end
    pruneFreeAgents(now)
    for _, fa in pairs(storage.freeAgents) do
        if isOwnFreeAgent(fa) and not fa.relayed then
            local p = encodeFreeAgent(fa, true)
            if p and comm:SendProtocol('STFA', p) then
                sendFreeAgentIlvl(fa)
            end
        elseif not fa.relayed and not isOwnFreeAgent(fa) and C_Timer and type(C_Timer.After) == 'function' and not pendingFaRelays[fa.name] then
            local monoNow = monotonicTime()
            local rec = recentFaRelayAt[fa.name]
            if not rec or rec.rev < (fa.rev or 0) or (monoNow - rec.at) >= RELAY_RECENT_WINDOW then
                local faName, rev, currentScope = fa.name, fa.rev, scopeKey
                pendingFaRelays[faName] = rev
                C_Timer.After(math.random(2, 15), function()
                    if pendingFaRelays[faName] ~= rev then return end
                    pendingFaRelays[faName] = nil
                    if not ensureStorage() or scopeKey ~= currentScope then return end
                    local cur = storage.freeAgents[faName]
                    if not cur or cur.relayed or cur.rev ~= rev or storage.freeAgentTombstones[faName] then return end
                    local p = encodeFreeAgent(cur, true)
                    if p and #(comm.queue or {}) <= 8 then
                        if comm:SendProtocol('STFARELAY', p) then
                            sendFreeAgentIlvl(cur)
                        end
                    end
                end)
            end
        end
    end
    for name, t in pairs(storage.freeAgentTombstones) do
        if type(t) == 'table' and (now - (t.deletedAt or 0)) <= FREE_AGENT_TTL then
            if type(t.owner) == 'string' and t.owner ~= '' and Statics:IsSameAltGroup(identity, t.owner) then
                local p = encodeFreeAgent({
                    name = name,
                    owner = t.owner,
                    classFile = 'WARRIOR',
                    level = 60,
                    roles = { 'D' },
                    days = { 'Пн' },
                    timeStart = '19:00',
                    timeEnd = '23:00',
                    style = 'progress',
                    note = '',
                    rev = t.rev or 1,
                    updatedAt = t.deletedAt or 0,
                }, false)
                if p then comm:SendProtocol('STFA', p) end
            end
        end
    end
end

function Statics:ResolveOnlineAlias(charName, ownerName)
    if type(charName) == 'string' and charName ~= '' and self:IsPlayerOnline(charName) then
        return charName
    end
    if type(ownerName) == 'string' and ownerName ~= '' and self:IsPlayerOnline(ownerName) then
        return ownerName
    end
    local alts = OldKraken.GuildRosterAlts
    if alts and type(alts.GetMemberGroup) == 'function' then
        local g = (type(charName) == 'string' and charName ~= '' and alts:GetMemberGroup(charName))
            or (type(ownerName) == 'string' and ownerName ~= '' and alts:GetMemberGroup(ownerName))
        if g and type(g.members) == 'table' then
            for _, m in ipairs(g.members) do
                if type(m) == 'string' and m ~= '' and self:IsPlayerOnline(m) then
                    return m
                end
            end
        end
    end
    return nil
end

function Statics:IsSameAltGroup(a, b)
    if type(a) ~= 'string' or type(b) ~= 'string' or a == '' or b == '' then return false end
    if a == b then return true end
    local alts = OldKraken.GuildRosterAlts
    if alts and type(alts.GetMemberGroup) == 'function' then
        local g = alts:GetMemberGroup(a)
        if g and type(g.members) == 'table' then
            for _, m in ipairs(g.members) do
                if m == b then return true end
            end
        end
    end
    return false
end

local function canSupersedeFreeAgentTombstone(tomb, owner)
    if not tomb then return true end
    if type(tomb.owner) ~= 'string' or tomb.owner == '' then return false end
    return Statics:IsSameAltGroup(tomb.owner, owner)
end

function Statics._applyIncomingFreeAgent(sender, payload, isRelay)
    if not ensureStorage() then return end
    if not isStaticIngressAllowed(sender) then return end
    local fa, isActive = decodeFreeAgent(payload)
    if not fa then return end
    if not Statics:IsSameAltGroup(fa.owner, fa.name) then return end
    if isRelay then
        if not isActive then return end
        if type(sender) ~= 'string' or sender == '' or sender == fa.owner or sender == fa.name
            or Statics:IsSameAltGroup(sender, fa.owner) or Statics:IsSameAltGroup(sender, fa.name) then
            return
        end
    elseif sender ~= fa.owner and sender ~= fa.name
        and not Statics:IsSameAltGroup(sender, fa.owner)
        and not Statics:IsSameAltGroup(sender, fa.name) then
        return
    end
    local now = nowTime()
    if (now - fa.updatedAt) > FREE_AGENT_TTL then return end
    local existing = storage.freeAgents[fa.name]
    local tomb = storage.freeAgentTombstones[fa.name]
    if isRelay then
        recentFaRelayAt[fa.name] = { rev = fa.rev or 0, at = monotonicTime() }
        pendingFaRelays[fa.name] = nil
        if tomb then return end

        -- A relayed copy of our own profile can restore authoritative ownership
        -- after SavedVariables loss or when logging in from another machine.
        if isOwnFreeAgent(fa) then
            if existing and not existing.relayed then return end
            if existing then
                if not isOwnFreeAgent(existing)
                    or not Statics:IsSameAltGroup(existing.owner, fa.owner) then
                    return
                end
                -- Keep whichever copy has the newer revision/timestamp, but
                -- promote the locally retained copy even when the relay is equal
                -- or older: the current character/alt group confirms ownership.
                if fa.rev > (existing.rev or 0)
                    or (fa.rev == (existing.rev or 0)
                        and (fa.updatedAt or 0) > (existing.updatedAt or 0)) then
                    storage.freeAgents[fa.name] = fa
                else
                    fa = existing
                end
            else
                local cnt = 0
                for _ in pairs(storage.freeAgents) do cnt = cnt + 1 end
                if cnt >= MAX_FREE_AGENTS then return end
                storage.freeAgents[fa.name] = fa
            end
            fa.relayed = nil
            fireChanged()
            return
        end

        if existing then
            if not existing.relayed then return end
            if existing.owner ~= fa.owner or fa.rev < existing.rev then return end
            if fa.rev == existing.rev and (fa.updatedAt or 0) <= (existing.updatedAt or 0) then return end
        else
            local cnt = 0
            for _ in pairs(storage.freeAgents) do cnt = cnt + 1 end
            if cnt >= MAX_FREE_AGENTS then return end
        end
        fa.relayed = true
        storage.freeAgents[fa.name] = fa
    elseif isActive then
        if tomb and (not canSupersedeFreeAgentTombstone(tomb, fa.owner) or fa.rev <= (tomb.rev or 0)) then return end
        if existing and not existing.relayed then
            if existing.owner ~= fa.owner and not Statics:IsSameAltGroup(existing.owner, fa.owner) then return end
            if existing.rev > fa.rev or (existing.rev == fa.rev and (existing.updatedAt or 0) >= fa.updatedAt) then return end
        elseif not existing then
            local cnt = 0
            for _ in pairs(storage.freeAgents) do cnt = cnt + 1 end
            if cnt >= MAX_FREE_AGENTS then return end
        end
        pendingFaRelays[fa.name] = nil
        storage.freeAgentTombstones[fa.name] = nil
        storage.freeAgents[fa.name] = fa
    else
        if tomb and (not canSupersedeFreeAgentTombstone(tomb, fa.owner) or (tomb.rev or 0) >= fa.rev) then return end
        if existing and not existing.relayed then
            if existing.owner ~= fa.owner and not Statics:IsSameAltGroup(existing.owner, fa.owner) then return end
            if existing.rev > fa.rev then return end
        end
        pendingFaRelays[fa.name] = nil
        storage.freeAgents[fa.name] = nil
        storage.freeAgentTombstones[fa.name] = { rev = fa.rev, deletedAt = fa.updatedAt, owner = fa.owner }
    end
    fireChanged()
end

function Statics._applyIncomingFreeAgentIlvl(sender, payload)
    if not ensureStorage() then return end
    if not isStaticIngressAllowed(sender) then return end
    local fields = codec._unpackFields(payload, 4)
    if not fields or #fields ~= 4 then return end
    local name, owner, rev, ilvl = fields[1], fields[2], tonumber(fields[3]), normalizeItemLevel(fields[4])
    if not validText(name, 1, 64) or not validText(owner, 1, 64) then return end
    if not rev or rev < 1 or math.floor(rev) ~= rev or not ilvl then return end
    if not Statics:IsSameAltGroup(owner, name) then return end

    local tomb = storage.freeAgentTombstones[name]
    if tomb and (tomb.rev or 0) >= rev then return end

    local fa = storage.freeAgents[name]
    if type(fa) ~= 'table' then return end
    if fa.owner ~= owner or fa.rev ~= rev then return end

    if fa.relayed then
        if type(sender) ~= 'string' or sender == '' or sender == fa.owner or sender == fa.name
            or Statics:IsSameAltGroup(sender, fa.owner) or Statics:IsSameAltGroup(sender, fa.name) then
            return
        end
    else
        if sender ~= fa.owner and sender ~= fa.name
            and not Statics:IsSameAltGroup(sender, fa.owner)
            and not Statics:IsSameAltGroup(sender, fa.name) then
            return
        end
    end

    if fa.ilvl == ilvl then return end
    fa.ilvl = ilvl
    fireChanged()
end

function Statics._applyIncomingFaInvite(sender, payload)
    if not ensureStorage() then return end
    if not isStaticIngressAllowed(sender) then return end
    local fields = codec._unpackFields(payload, 8)
    if not fields or #fields ~= 8 then return end
    local id, staticId, staticName, rl, targetName, role, reserveFlag, note = fields[1], fields[2], fields[3], fields[4], fields[5], fields[6], fields[7], fields[8]
    if sender ~= rl then return end
    if not validText(id, 1, 48) or not validText(staticId, 1, 32) or not validText(staticName, 1, MAX_NAME_BYTES) then return end
    if not validText(targetName, 1, 64) or not VALID_ROLES[role] then return end
    if reserveFlag ~= '0' and reserveFlag ~= '1' then return end
    if type(note) ~= 'string' or #note > MAX_NOTE_BYTES then return end
    if not identity or not Statics:IsSameAltGroup(identity, targetName) then return end
    local s = storage.items[staticId]
    if s and s.rl ~= rl then return end
    if not s and storage.tombstones[staticId] then return end
    if storage.myFaInvites[id] then return end

    local now = nowTime()
    storage.myFaInvites[id] = {
        id = id,
        staticId = staticId,
        staticName = staticName,
        rl = rl,
        targetName = targetName,
        role = role,
        reserve = (reserveFlag == '1'),
        note = note,
        status = 'pending',
        updatedAt = now,
    }
    chatInfo(string.format(T('Отримано запрошення в статик «%s» від %s (%s).'), staticName, rl, targetName))
    fireChanged()
end

function Statics._applyIncomingFaInviteResponse(sender, payload)
    if not ensureStorage() then return end
    local fields = codec._unpackFields(payload, 4)
    if not fields or #fields ~= 4 then return end
    local id, staticId, targetName, decision = fields[1], fields[2], fields[3], fields[4]
    if decision ~= 'accepted' and decision ~= 'declined' then return end
    local s = storage.items[staticId]
    if not s or s.rl ~= identity then return end
    local inv = storage.sentFaInvites[staticId .. '\001' .. targetName]
    if not inv or inv.id ~= id then return end
    if inv.targetOwner and sender ~= inv.targetOwner and sender ~= targetName
        and not Statics:IsSameAltGroup(sender, targetName)
        and not Statics:IsSameAltGroup(sender, inv.targetOwner) then
        return
    end

    local now = nowTime()
    if decision == 'accepted' then
        local mainCount = Statics:GetRosterCounts(s)
        local isReserve = inv.reserve or (mainCount >= (tonumber(s.size) or 20))
        local candidate, spayload = nil, nil
        if not Statics:IsInRoster(s.id, targetName) then
            local candidateErr
            candidate, candidateErr = cloneStaticForCandidate(s, now)
            if not candidate then return false, candidateErr or 'invalid_roster' end
            candidate.roster[#candidate.roster + 1] = {
                name = targetName,
                classFile = inv.classFile or 'WARRIOR',
                role = inv.role or 'D',
                reserve = isReserve and true or nil,
            }
            if not isReserve and candidate.needs and (candidate.needs[inv.role] or 0) > 0 then
                candidate.needs[inv.role] = candidate.needs[inv.role] - 1
            end
            local encErr
            spayload, encErr = encodeStatic(candidate)
            if not spayload then return false, encErr or 'too_large' end
        end
        inv.status = decision
        inv.updatedAt = now
        if candidate then
            s.roster = candidate.roster
            s.needs = candidate.needs
            s.rev = candidate.rev
            s.updatedAt = candidate.updatedAt
            if spayload and comm and comm.ready then
                comm:SendProtocol('STUPD', spayload)
            end
        end
        if not isReserve then
            local myInv = storage.myFaInvites[id]
            if myInv and myInv.status == 'accepted' and not myInv.reserve then
                local fa = storage.freeAgents[targetName]
                if fa and isOwnFreeAgent(fa) then
                    Statics:RemoveFreeAgent(targetName)
                end
            end
        end
        chatInfo(string.format(T('%s прийняв(ла) запрошення в статик «%s».'), targetName, s.name))
    else
        inv.status = decision
        inv.updatedAt = now
        chatInfo(string.format(T('%s відхилив(ла) запрошення в статик «%s».'), targetName, s.name))
    end
    fireChanged()
    return true
end

function Statics:GetFreeAgents(filters)
    if not ensureStorage() then return {} end
    pruneFreeAgents(nowTime())
    local f = type(filters) == 'table' and filters or {}
    local q = type(f.search) == 'string' and f.search ~= '' and toLower(f.search) or nil
    local out = {}
    for _, fa in pairs(storage.freeAgents) do
        local ok = true
        if f.role and VALID_ROLES[f.role] then
            local hasRole = false
            for _, r in ipairs(fa.roles or {}) do
                if r == f.role then hasRole = true; break end
            end
            if not hasRole then ok = false end
        end
        if ok and f.day and DAY_INDEX[f.day] then
            local hasDay = false
            for _, d in ipairs(fa.days or {}) do
                if d == f.day then hasDay = true; break end
            end
            if not hasDay then ok = false end
        end
        if ok and f.style and VALID_STYLES[f.style] and fa.style ~= f.style then ok = false end
        if ok and f.onlineOnly and not self:ResolveOnlineAlias(fa.name, fa.owner) then ok = false end
        if ok and q then
            local nm = toLower(fa.name or '')
            local nt = toLower(fa.note or '')
            if not nm:find(q, 1, true) and not nt:find(q, 1, true) then ok = false end
        end
        if ok then out[#out + 1] = fa end
    end
    table.sort(out, function(a, b)
        local oa = self:ResolveOnlineAlias(a.name, a.owner) and 1 or 0
        local ob = self:ResolveOnlineAlias(b.name, b.owner) and 1 or 0
        if oa ~= ob then return oa > ob end
        if (a.updatedAt or 0) ~= (b.updatedAt or 0) then return (a.updatedAt or 0) > (b.updatedAt or 0) end
        return tostring(a.name or '') < tostring(b.name or '')
    end)
    return out
end

function Statics:GetMyFreeAgents()
    if not ensureStorage() then return {} end
    local out = {}
    for _, fa in pairs(storage.freeAgents) do
        if not fa.relayed and isOwnFreeAgent(fa) then
            out[#out + 1] = fa
        end
    end
    table.sort(out, function(a, b) return tostring(a.name or '') < tostring(b.name or '') end)
    return out
end

function Statics:PublishFreeAgent(opts)
    if not ensureStorage() or not identity or type(opts) ~= 'table' then return nil, 'invalid' end
    local name = opts.name or identity
    if not validText(name, 1, 64) then return nil, 'invalid_name' end
    if not Statics:IsSameAltGroup(identity, name) then return nil, 'forbidden' end
    local roles = normalizeRoles(opts.roles)
    if #roles == 0 then return nil, 'invalid_roles' end
    local days = normalizeDays(opts.days)
    if #days == 0 then return nil, 'invalid_days' end
    local timeStart = opts.timeStart or '19:00'
    local timeEnd = opts.timeEnd or '23:00'
    if not isValidTime(timeStart) or not isValidTime(timeEnd) then return nil, 'invalid_time' end
    local style = VALID_STYLES[opts.style] and opts.style or 'progress'
    local note = type(opts.note) == 'string' and opts.note or ''
    if #note > MAX_NOTE_BYTES or note:find('[%z\1-\31\127]') then return nil, 'invalid_note' end

    local existing = storage.freeAgents[name]
    local tomb = storage.freeAgentTombstones[name]
    local rev = math.max(existing and existing.rev or 0, tomb and tomb.rev or 0) + 1
    local now = nowTime()
    local ilvl = normalizeItemLevel(opts.ilvl) or getPlayerEquippedItemLevel(name)
    local fa = {
        name = name,
        owner = identity,
        classFile = opts.classFile or 'WARRIOR',
        level = tonumber(opts.level) or 60,
        ilvl = ilvl,
        roles = roles,
        days = days,
        timeStart = timeStart,
        timeEnd = timeEnd,
        style = style,
        note = note,
        rev = rev,
        updatedAt = now,
    }
    storage.freeAgentTombstones[name] = nil
    storage.freeAgents[name] = fa
    local p = encodeFreeAgent(fa, true)
    if p and comm and comm.ready then
        if comm:SendProtocol('STFA', p) then
            sendFreeAgentIlvl(fa)
        end
    end
    fireChanged()
    return fa
end

function Statics:RemoveFreeAgent(charName)
    if not ensureStorage() or not identity then return false end
    local name = charName or identity
    local existing = storage.freeAgents[name]
    if not existing or not isOwnFreeAgent(existing) then return false end
    local rev = (existing.rev or 1) + 1
    local now = nowTime()
    pendingFaRelays[name] = nil
    storage.freeAgents[name] = nil
    storage.freeAgentTombstones[name] = { rev = rev, deletedAt = now, owner = existing.owner or identity }
    local stub = {
        name = existing.name,
        owner = existing.owner or identity,
        classFile = existing.classFile,
        level = existing.level,
        roles = existing.roles,
        days = existing.days,
        timeStart = existing.timeStart,
        timeEnd = existing.timeEnd,
        style = existing.style,
        note = '',
        rev = rev,
        updatedAt = now,
    }
    local p = encodeFreeAgent(stub, false)
    if p and comm and comm.ready then
        comm:SendProtocol('STFA', p)
    end
    fireChanged()
    return true
end

function Statics:GetSentFreeAgentInvite(staticId, targetName)
    if not ensureStorage() or not staticId or not targetName then return nil end
    return storage.sentFaInvites[staticId .. '\001' .. targetName]
end

function Statics:InviteFreeAgent(targetName, staticId, opts)
    if not ensureStorage() or not identity then return false, 'not_ready' end
    local s = storage.items[staticId]
    if not s or s.rl ~= identity then return false, 'not_owner' end
    local fa = storage.freeAgents[targetName]
    if not fa then return false, 'not_found' end
    if self:IsInRoster(staticId, targetName) then return false, 'already_in_roster' end
    local key = staticId .. '\001' .. targetName
    local prev = storage.sentFaInvites[key]
    if prev and (prev.status == 'pending' or prev.status == 'waiting') then return false, 'already_invited' end

    local o = type(opts) == 'table' and opts or {}
    local role = VALID_ROLES[o.role] and o.role or (fa.roles and fa.roles[1]) or 'D'
    local mainCount = self:GetRosterCounts(s)
    local isReserve = (o.reserve == true) or (mainCount >= (tonumber(s.size) or 20))
    local note = type(o.note) == 'string' and o.note:sub(1, MAX_NOTE_BYTES) or ''

    local id = string.format('fai_%d_%d', nowTime(), math.random(100, 999))
    local payload = codec._pack({ id, s.id, s.name, identity, targetName, role, isReserve and '1' or '0', note })
    if not payload or #payload > 2560 then return false, 'payload_too_large' end

    local recipient = self:ResolveOnlineAlias(targetName, fa.owner)
    local status = 'waiting'
    local commId = nil
    if recipient and comm and comm.ready then
        nextFaInviteAttempt[id] = nowTime() + 30
        local ok, sentId = comm:SendProtocol('STFAINV', payload, recipient)
        if ok then
            status = 'pending'
            commId = sentId
        end
    end
    storage.sentFaInvites[key] = {
        id = id,
        staticId = s.id,
        targetName = targetName,
        targetOwner = fa.owner,
        classFile = fa.classFile,
        role = role,
        reserve = isReserve,
        note = note,
        commId = commId,
        status = status,
        updatedAt = nowTime(),
    }
    fireChanged()
    return true, status
end

function Statics:SendPendingFaInvites()
    if not ensureStorage() or not identity or not comm or not comm.ready then return 0 end
    local now = nowTime()
    local sent = 0
    for _, inv in pairs(storage.sentFaInvites) do
        if type(inv) == 'table' and inv.status == 'waiting' and (not nextFaInviteAttempt[inv.id] or now >= nextFaInviteAttempt[inv.id]) then
            local s = storage.items[inv.staticId]
            if s and s.rl == identity then
                local recipient = self:ResolveOnlineAlias(inv.targetName, inv.targetOwner)
                if recipient then
                    nextFaInviteAttempt[inv.id] = now + 30
                    local payload = codec._pack({ inv.id, s.id, s.name, identity, inv.targetName, inv.role or 'D', inv.reserve and '1' or '0', inv.note or '' })
                    if payload and #payload <= 2560 then
                        local ok, sentId = comm:SendProtocol('STFAINV', payload, recipient)
                        if ok then
                            inv.status = 'pending'
                            inv.commId = sentId
                            inv.updatedAt = now
                            sent = sent + 1
                        end
                    end
                end
            end
        end
    end
    if sent > 0 then fireChanged() end
    return sent
end

function Statics:GetMyFreeAgentInvites()
    if not ensureStorage() then return {} end
    pruneFreeAgents(nowTime())
    local out = {}
    for _, inv in pairs(storage.myFaInvites) do
        out[#out + 1] = inv
    end
    table.sort(out, function(a, b) return (a.updatedAt or 0) > (b.updatedAt or 0) end)
    return out
end

function Statics:RespondFreeAgentInvite(inviteId, accept)
    if not ensureStorage() or not identity or not comm or not comm.ready then return false end
    local inv = storage.myFaInvites[inviteId]
    if not inv or inv.status ~= 'pending' then return false end
    if not Statics:IsSameAltGroup(identity, inv.targetName) then return false end
    local decision = accept and 'accepted' or 'declined'
    local payload = codec._pack({ inv.id, inv.staticId, inv.targetName, decision })
    local ok, sentId = comm:SendProtocol('STFAINVR', payload, inv.rl)
    if not ok then return false end
    inv.status = decision
    inv.commId = sentId
    inv.updatedAt = nowTime()
    fireChanged()
    return true
end

local STATIC_ROLE_TO_EVENT_ROLE = {
    T = 'tank',
    H = 'healer',
    D = 'dps',
}

local DEFAULT_RAID_ACTIVITY_BY_SIZE = {
    [40] = 'onyxia',
    [20] = 'hyjalsummit',
    [10] = 'barrowdeeps',
}

local function defaultRaidActivityForSize(size)
    local n = tonumber(size) or 20
    return DEFAULT_RAID_ACTIVITY_BY_SIZE[n] or ''
end

function Statics:GetNextEventTime(staticOrId, refNow)
    local s = type(staticOrId) == 'table' and staticOrId or self:GetStatic(staticOrId)
    if type(s) ~= 'table' then return nil end
    local now = tonumber(refNow) or nowTime()
    local h, m = 20, 0
    if type(s.timeStart) == 'string' then
        local ph, pm = s.timeStart:match('^(%d%d):(%d%d)$')
        if ph and pm then
            h, m = tonumber(ph), tonumber(pm)
        end
    end
    if type(date) ~= 'function' or type(time) ~= 'function' then
        return now + 86400
    end
    local daySet = {}
    local hasDays = false
    if type(s.days) == 'table' then
        for _, d in ipairs(s.days) do
            local idx = DAY_INDEX[d]
            if idx then
                daySet[idx] = true
                hasDays = true
            end
        end
    end
    local base = date('*t', now)
    if not base then return now + 86400 end
    local minFuture = now + 300
    local best = nil
    for offset = 0, 7 do
        local candidateDay = time({
            year = base.year,
            month = base.month,
            day = base.day + offset,
            hour = h,
            min = m,
            sec = 0,
        })
        if candidateDay and candidateDay > minFuture then
            if not hasDays then
                if offset >= 1 then
                    best = candidateDay
                    break
                end
            else
                local cdt = date('*t', candidateDay)
                local isoWday = cdt and ((cdt.wday == 1) and 7 or (cdt.wday - 1)) or nil
                if isoWday and daySet[isoWday] then
                    best = candidateDay
                    break
                end
            end
        end
    end
    if not best then
        best = time({
            year = base.year,
            month = base.month,
            day = base.day + 1,
            hour = h,
            min = m,
            sec = 0,
        }) or (now + 86400)
    end
    return best
end

function Statics:BuildEventSeed(staticOrId, refNow)
    local s = type(staticOrId) == 'table' and staticOrId or self:GetStatic(staticOrId)
    if type(s) ~= 'table' then return nil end
    local roster = {}
    local mainCount, reserveCount = 0, 0
    if type(s.roster) == 'table' then
        for _, m in ipairs(s.roster) do
            if type(m) == 'table' and validText(m.name, 1, 128) then
                local evRole = STATIC_ROLE_TO_EVENT_ROLE[m.role] or 'dps'
                local isReserve = (m.reserve == true)
                roster[#roster + 1] = {
                    name = m.name,
                    role = evRole,
                    status = isReserve and 'reserve' or 'accepted',
                }
                if isReserve then
                    reserveCount = reserveCount + 1
                else
                    mainCount = mainCount + 1
                end
            end
        end
    end
    local parts = {}
    if type(s.desc) == 'string' and s.desc ~= '' then
        parts[#parts + 1] = s.desc
    end
    local metaBits = {}
    if type(s.loot) == 'string' and s.loot ~= '' then
        metaBits[#metaBits + 1] = T('Лут: ') .. s.loot
    end
    if type(s.name) == 'string' and s.name ~= '' then
        metaBits[#metaBits + 1] = string.format(T('Статик: %s'), s.name)
    end
    if #metaBits > 0 then
        parts[#parts + 1] = table.concat(metaBits, ' · ')
    end
    local description = sanitizeSingleLineUtf8(table.concat(parts, ' | '), 400)
    local size = tonumber(s.size) or 20
    if size < 2 then size = 2 elseif size > 40 then size = 40 end
    return {
        staticId = s.id,
        staticName = s.name or '',
        title = sanitizeSingleLineUtf8(s.name or '', 100),
        description = description,
        kind = 'raid',
        size = size,
        activity = defaultRaidActivityForSize(size),
        when = self:GetNextEventTime(s, refNow),
        roster = roster,
        mainCount = mainCount,
        reserveCount = reserveCount,
    }
end

-- Boss rotation planner (local additive data on s.rotations)
local ROTATION_GROUP_SIZE = 5
local ROTATION_NAME_MAX_BYTES = 80
local ROTATION_MAX_PRESETS = 20

local function cloneArray(src)
    local out = {}
    if type(src) == 'table' then
        for i = 1, #src do
            out[i] = src[i]
        end
    end
    return out
end

local function cloneRotationPreset(p)
    if type(p) ~= 'table' then return nil end
    local groups = {}
    if type(p.groups) == 'table' then
        for g = 1, #p.groups do
            groups[g] = cloneArray(p.groups[g])
        end
    end
    local roleOverrides = nil
    if type(p.roleOverrides) == 'table' then
        roleOverrides = {}
        for k, v in pairs(p.roleOverrides) do
            if type(k) == 'string' and (v == 'T' or v == 'H' or v == 'D') then
                roleOverrides[k] = v
            end
        end
        if next(roleOverrides) == nil then roleOverrides = nil end
    end
    local syncedStatuses = nil
    if type(p.syncedStatuses) == 'table' then
        syncedStatuses = {}
        for k, v in pairs(p.syncedStatuses) do
            if type(k) == 'string' and (v == 'accepted' or v == 'reserve') then
                syncedStatuses[k] = v
            end
        end
        if next(syncedStatuses) == nil then syncedStatuses = nil end
    end
    return {
        id = p.id or ('rot-' .. tostring(math.random(100000, 999999))),
        name = sanitizeSingleLineUtf8(tostring(p.name or ''), ROTATION_NAME_MAX_BYTES),
        groups = groups,
        bench = cloneArray(p.bench),
        roleOverrides = roleOverrides,
        syncedStatuses = syncedStatuses,
    }
end

local function targetGroupCount(s)
    local size = tonumber(s and s.size) or 20
    local count = math.ceil(size / ROTATION_GROUP_SIZE)
    if count < 2 then count = 2 end
    if count > 8 then count = 8 end
    return count
end

local function buildRotationFromRoster(s, name)
    local gCount = targetGroupCount(s)
    local groups = {}
    for g = 1, gCount do
        groups[g] = {}
    end
    local bench = {}
    local curG = 1
    if type(s and s.roster) == 'table' then
        for _, m in ipairs(s.roster) do
            if type(m) == 'table' and type(m.name) == 'string' and m.name ~= '' then
                if m.reserve == true then
                    bench[#bench + 1] = m.name
                else
                    while curG <= gCount and #groups[curG] >= ROTATION_GROUP_SIZE do
                        curG = curG + 1
                    end
                    if curG <= gCount then
                        groups[curG][#groups[curG] + 1] = m.name
                    else
                        bench[#bench + 1] = m.name
                    end
                end
            end
        end
    end
    return {
        id = 'rot-' .. tostring(nowTime()) .. '-' .. tostring(math.random(100, 999)),
        name = sanitizeSingleLineUtf8(name or T('Базовий склад'), ROTATION_NAME_MAX_BYTES),
        groups = groups,
        bench = bench,
    }
end

local function resolveRotationTarget(self, staticOrId)
    if type(staticOrId) == 'table' then return staticOrId end
    return self:GetStatic(staticOrId)
end

local function getZoneArray(preset, zone, groupIdx)
    if type(preset) ~= 'table' then return nil end
    if zone == 'bench' then
        if type(preset.bench) ~= 'table' then preset.bench = {} end
        return preset.bench
    end
    if zone == 'group' and type(groupIdx) == 'number' and groupIdx >= 1 then
        if type(preset.groups) ~= 'table' then preset.groups = {} end
        if type(preset.groups[groupIdx]) ~= 'table' then preset.groups[groupIdx] = {} end
        return preset.groups[groupIdx]
    end
    return nil
end

function Statics:GetRotations(staticOrId)
    local s = resolveRotationTarget(self, staticOrId)
    if type(s) ~= 'table' then return {} end
    if type(s.rotations) ~= 'table' then return {} end
    return s.rotations
end

local function getCurrentGroupMemberSet()
    local set = {}
    if type(IsInRaid) == 'function' and IsInRaid() then
        if type(GetNumGroupMembers) == 'function' and type(GetRaidRosterInfo) == 'function' then
            local count = GetNumGroupMembers() or 0
            for i = 1, count do
                local rName = GetRaidRosterInfo(i)
                if type(rName) == 'string' and rName ~= '' then
                    set[rName] = true
                end
            end
        end
        return set
    end
    if type(UnitName) == 'function' then
        for i = 1, 4 do
            local ok, first, last = pcall(UnitName, 'party' .. i)
            if ok and type(first) == 'string' and first ~= '' then
                set[first] = true
                if type(last) == 'string' and last ~= '' then
                    set[first .. ' ' .. last] = true
                    set[first .. '-' .. last] = true
                end
            end
        end
    end
    return set
end

local function removeNameFromArray(arr, target)
    if type(arr) ~= 'table' then return false end
    local removed = false
    local write = 1
    for read = 1, #arr do
        if arr[read] == target then
            removed = true
        else
            arr[write] = arr[read]
            write = write + 1
        end
    end
    for i = write, #arr do
        arr[i] = nil
    end
    return removed
end

local function placeNameInFirstOpenGroup(preset, gCount, memberName)
    for g = 1, gCount do
        if type(preset.groups[g]) ~= 'table' then preset.groups[g] = {} end
        if #preset.groups[g] < ROTATION_GROUP_SIZE then
            preset.groups[g][#preset.groups[g] + 1] = memberName
            return true
        end
    end
    return false
end

local function pruneRotationArray(arr, allowed, inGroup)
    if type(arr) ~= 'table' then return end
    local write = 1
    for read = 1, #arr do
        local memberName = arr[read]
        if type(memberName) == 'string' and memberName ~= '' and (allowed[memberName] or inGroup[memberName]) then
            arr[write] = memberName
            write = write + 1
        end
    end
    for i = write, #arr do
        arr[i] = nil
    end
end

function Statics:EnsureDefaultRotation(staticOrId)
    local s = resolveRotationTarget(self, staticOrId)
    if type(s) ~= 'table' then return nil, 'not_found' end
    if type(s.rotations) ~= 'table' then s.rotations = {} end
    if #s.rotations == 0 then
        s.rotations[1] = buildRotationFromRoster(s, T('Базовий склад'))
    end
    -- Ensure every preset has valid group arrays up to targetGroupCount(s)
    -- and includes any roster members added after the preset was created.
    local gCount = targetGroupCount(s)
    local hasRoster = type(s.roster) == 'table' and #s.roster > 0
    local shouldPrune = s.pruneUnlisted == true
    local allowed = nil
    local inGroup = nil
    if shouldPrune then
        allowed = {}
        if type(s.roster) == 'table' then
            for _, m in ipairs(s.roster) do
                if type(m) == 'table' and type(m.name) == 'string' and m.name ~= '' then
                    allowed[m.name] = true
                end
            end
        end
        inGroup = getCurrentGroupMemberSet()
    end
    for _, p in ipairs(s.rotations) do
        if type(p.groups) ~= 'table' then p.groups = {} end
        for g = 1, gCount do
            if type(p.groups[g]) ~= 'table' then p.groups[g] = {} end
        end
        if type(p.bench) ~= 'table' then p.bench = {} end
        if shouldPrune then
            for g = 1, #p.groups do
                pruneRotationArray(p.groups[g], allowed, inGroup)
            end
            pruneRotationArray(p.bench, allowed, inGroup)
            if type(p.roleOverrides) == 'table' then
                for k in pairs(p.roleOverrides) do
                    if not allowed[k] and not inGroup[k] then
                        p.roleOverrides[k] = nil
                    end
                end
                if next(p.roleOverrides) == nil then p.roleOverrides = nil end
            end
            if type(p.syncedStatuses) == 'table' then
                for k in pairs(p.syncedStatuses) do
                    if not allowed[k] and not inGroup[k] then
                        p.syncedStatuses[k] = nil
                    end
                end
            end
        end
        if hasRoster then
            local present = {}
            for _, grp in pairs(p.groups) do
                if type(grp) == 'table' then
                    for _, memberName in ipairs(grp) do
                        if type(memberName) == 'string' and memberName ~= '' then
                            present[memberName] = true
                        end
                    end
                end
            end
            for _, memberName in ipairs(p.bench) do
                if type(memberName) == 'string' and memberName ~= '' then
                    present[memberName] = true
                end
            end
            if s.isEvent == true and type(p.syncedStatuses) ~= 'table' then
                p.syncedStatuses = {}
            end
            for _, m in ipairs(s.roster) do
                if type(m) == 'table' and type(m.name) == 'string' and m.name ~= '' then
                    local curStatus = (m.reserve == true) and 'reserve' or 'accepted'
                    if not present[m.name] then
                        if s.isEvent == true and curStatus == 'accepted' then
                            if not placeNameInFirstOpenGroup(p, gCount, m.name) then
                                p.bench[#p.bench + 1] = m.name
                            end
                        else
                            p.bench[#p.bench + 1] = m.name
                        end
                        present[m.name] = true
                    elseif s.isEvent == true then
                        local prevStatus = p.syncedStatuses[m.name]
                        if prevStatus ~= nil and prevStatus ~= curStatus then
                            if curStatus == 'reserve' then
                                local wasInGroup = false
                                for g = 1, #p.groups do
                                    if removeNameFromArray(p.groups[g], m.name) then
                                        wasInGroup = true
                                    end
                                end
                                if wasInGroup then
                                    local alreadyBench = false
                                    for i = 1, #p.bench do
                                        if p.bench[i] == m.name then alreadyBench = true; break end
                                    end
                                    if not alreadyBench then
                                        p.bench[#p.bench + 1] = m.name
                                    end
                                end
                            elseif curStatus == 'accepted' then
                                if removeNameFromArray(p.bench, m.name) then
                                    if not placeNameInFirstOpenGroup(p, gCount, m.name) then
                                        p.bench[#p.bench + 1] = m.name
                                    end
                                end
                            end
                        end
                    end
                    if s.isEvent == true then
                        p.syncedStatuses[m.name] = curStatus
                    end
                end
            end
            if s.isEvent == true and type(p.syncedStatuses) == 'table' and next(p.syncedStatuses) == nil then
                p.syncedStatuses = nil
            end
        end
    end
    return s.rotations
end

function Statics:AddRotationPreset(staticOrId, name, copyFromIndex)
    local s = resolveRotationTarget(self, staticOrId)
    if type(s) ~= 'table' then return nil, 'not_found' end
    local list = self:EnsureDefaultRotation(s)
    if #list >= ROTATION_MAX_PRESETS then return nil, 'limit_reached' end
    local cleanName = sanitizeSingleLineUtf8(tostring(name or ''), ROTATION_NAME_MAX_BYTES)
    if cleanName == '' then return nil, 'empty_name' end
    local preset
    local src = (type(copyFromIndex) == 'number' and list[copyFromIndex]) or list[#list]
    if src then
        preset = cloneRotationPreset(src)
        preset.id = 'rot-' .. tostring(nowTime()) .. '-' .. tostring(math.random(100, 999))
        preset.name = cleanName
    else
        preset = buildRotationFromRoster(s, cleanName)
    end
    list[#list + 1] = preset
    return preset, #list
end

function Statics:DeleteRotationPreset(staticOrId, presetIndex)
    local s = resolveRotationTarget(self, staticOrId)
    if type(s) ~= 'table' or type(s.rotations) ~= 'table' then return false, 'not_found' end
    if #s.rotations <= 1 then return false, 'last_preset' end
    if type(presetIndex) ~= 'number' or presetIndex < 1 or presetIndex > #s.rotations then
        return false, 'invalid_index'
    end
    table.remove(s.rotations, presetIndex)
    return true
end

function Statics:SwapRotationSlots(staticOrId, presetIndex, srcZone, srcGroup, srcIdx, dstZone, dstGroup, dstIdx)
    local s = resolveRotationTarget(self, staticOrId)
    if type(s) ~= 'table' or type(s.rotations) ~= 'table' then return false end
    local preset = s.rotations[presetIndex]
    if not preset then return false end
    if srcZone == dstZone and srcGroup == dstGroup and srcIdx == dstIdx then return false end
    local arrA = getZoneArray(preset, srcZone, srcGroup)
    local arrB = getZoneArray(preset, dstZone, dstGroup)
    if not arrA or not arrB then return false end
    if not arrA[srcIdx] or not arrB[dstIdx] then return false end
    local tmp = arrA[srcIdx]
    arrA[srcIdx] = arrB[dstIdx]
    arrB[dstIdx] = tmp
    return true
end

function Statics:MoveRotationEntry(staticOrId, presetIndex, srcZone, srcGroup, srcIdx, dstZone, dstGroup)
    local s = resolveRotationTarget(self, staticOrId)
    if type(s) ~= 'table' or type(s.rotations) ~= 'table' then return false end
    local preset = s.rotations[presetIndex]
    if not preset then return false end
    if srcZone == dstZone and srcGroup == dstGroup then return false end
    local arrA = getZoneArray(preset, srcZone, srcGroup)
    local arrB = getZoneArray(preset, dstZone, dstGroup)
    if not arrA or not arrB or not arrA[srcIdx] then return false end
    if dstZone == 'group' and #arrB >= ROTATION_GROUP_SIZE then return false end
    local moved = table.remove(arrA, srcIdx)
    arrB[#arrB + 1] = moved
    return true
end

function Statics:CountPlayerBenchPresets(staticOrId, playerName)
    if type(playerName) ~= 'string' or playerName == '' then return 0, 0 end
    local list = self:GetRotations(staticOrId)
    local total = #list
    local count = 0
    for i = 1, total do
        local bench = list[i] and list[i].bench
        if type(bench) == 'table' then
            for j = 1, #bench do
                if bench[j] == playerName then
                    count = count + 1
                    break
                end
            end
        end
    end
    return count, total
end

local raidClassCache = {}

local function lookupExternalClassFile(self, playerName)
    if type(playerName) ~= 'string' or playerName == '' then return nil end
    if raidClassCache[playerName] then
        return raidClassCache[playerName]
    end
    if type(IsInRaid) == 'function' and IsInRaid() and type(GetNumGroupMembers) == 'function' and type(GetRaidRosterInfo) == 'function' then
        local count = GetNumGroupMembers() or 0
        for i = 1, count do
            local rName, _, _, _, _, classFile = GetRaidRosterInfo(i)
            if type(rName) == 'string' and rName ~= '' and type(classFile) == 'string' and classFile ~= '' then
                raidClassCache[rName] = classFile
                if rName == playerName then
                    return classFile
                end
            end
        end
    end
    local me = type(self.GetPlayerIdentity) == 'function' and self:GetPlayerIdentity() or nil
    if me and playerName == me and type(UnitClass) == 'function' then
        local ok, _, classFile = pcall(UnitClass, 'player')
        if ok and type(classFile) == 'string' and classFile ~= '' then
            return classFile
        end
    end
    if type(GetNumGuildMembers) == 'function' and type(GetGuildRosterInfo) == 'function' then
        local okNum, total = pcall(GetNumGuildMembers)
        if okNum and type(total) == 'number' then
            for i = 1, total do
                local okRow, gName, _, _, _, _, _, _, _, _, _, classFile = pcall(GetGuildRosterInfo, i)
                if okRow and gName == playerName and type(classFile) == 'string' and classFile ~= '' then
                    return classFile
                end
            end
        end
    end
    return nil
end

local PURE_DPS_CLASSES = {
    MAGE = true,
    ROGUE = true,
    HUNTER = true,
    WARLOCK = true,
}
local DEFAULT_ROLE_CYCLE = { 'T', 'H', 'D' }
local CLASS_ALLOWED_ROLES = {
    WARRIOR = { 'T', 'D' },
    PALADIN = { 'T', 'H', 'D' },
    DRUID   = { 'T', 'H', 'D' },
    SHAMAN  = { 'T', 'H', 'D' },
    PRIEST  = { 'H', 'D' },
    MAGE    = { 'D' },
    ROGUE   = { 'D' },
    HUNTER  = { 'D' },
    WARLOCK = { 'D' },
}

local function getAllowedRolesForClass(classFile)
    if classFile and CLASS_ALLOWED_ROLES[classFile] then
        return CLASS_ALLOWED_ROLES[classFile]
    end
    return DEFAULT_ROLE_CYCLE
end

local function isRoleAllowedForClass(classFile, role)
    local allowed = getAllowedRolesForClass(classFile)
    for i = 1, #allowed do
        if allowed[i] == role then return true end
    end
    return false
end

local function resolveRotationPlayerClassFile(self, s, playerName)
    if type(s) == 'table' and type(s.roster) == 'table' then
        for _, m in ipairs(s.roster) do
            if type(m) == 'table' and m.name == playerName and m.classFile then
                return m.classFile
            end
        end
    end
    return lookupExternalClassFile(self, playerName)
end

local function resolveRotationRosterMember(s, playerName)
    if type(s) == 'table' and type(s.roster) == 'table' then
        for _, m in ipairs(s.roster) do
            if type(m) == 'table' and m.name == playerName then
                return m
            end
        end
    end
    return nil
end

local function copyRoleList(list)
    local out = {}
    for i = 1, #list do out[i] = list[i] end
    return out
end

function Statics:GetAllowedRolesForClass(classFile)
    return copyRoleList(getAllowedRolesForClass(classFile))
end

function Statics:GetAllowedRotationRoles(staticOrId, playerName)
    local s = resolveRotationTarget(self, staticOrId)
    local classFile = resolveRotationPlayerClassFile(self, s, playerName)
    return copyRoleList(getAllowedRolesForClass(classFile))
end

function Statics:SetRotationRoleOverride(staticOrId, presetIdx, playerName, role)
    local s = resolveRotationTarget(self, staticOrId)
    if type(s) ~= 'table' or type(s.rotations) ~= 'table' then return nil end
    if type(playerName) ~= 'string' or playerName == '' then return nil end
    local preset = s.rotations[tonumber(presetIdx) or 1]
    if type(preset) ~= 'table' then return nil end
    if role == nil then
        if type(preset.roleOverrides) == 'table' then
            preset.roleOverrides[playerName] = nil
            if next(preset.roleOverrides) == nil then preset.roleOverrides = nil end
        end
        return nil
    end
    local classFile = resolveRotationPlayerClassFile(self, s, playerName)
    if not isRoleAllowedForClass(classFile, role) then return nil end
    local rosterMember = resolveRotationRosterMember(s, playerName)
    if rosterMember and rosterMember.role == role then
        if type(preset.roleOverrides) == 'table' then
            preset.roleOverrides[playerName] = nil
            if next(preset.roleOverrides) == nil then preset.roleOverrides = nil end
        end
        return role
    end
    if type(preset.roleOverrides) ~= 'table' then preset.roleOverrides = {} end
    preset.roleOverrides[playerName] = role
    return role
end

function Statics:CycleRotationRoleOverride(staticOrId, presetIdx, playerName)
    local s = resolveRotationTarget(self, staticOrId)
    if type(s) ~= 'table' or type(s.rotations) ~= 'table' then return nil end
    if type(playerName) ~= 'string' or playerName == '' then return nil end
    local preset = s.rotations[tonumber(presetIdx) or 1]
    if type(preset) ~= 'table' then return nil end
    local classFile = resolveRotationPlayerClassFile(self, s, playerName)
    local allowed = getAllowedRolesForClass(classFile)
    if #allowed <= 1 then
        if type(preset.roleOverrides) == 'table' then
            preset.roleOverrides[playerName] = nil
        end
        return nil
    end
    local rosterMember = resolveRotationRosterMember(s, playerName)
    local baseRole = rosterMember and rosterMember.role or nil
    local cur = type(preset.roleOverrides) == 'table' and preset.roleOverrides[playerName] or nil
    local effectiveCur = cur or baseRole
    local nextRole
    if effectiveCur == nil then
        nextRole = allowed[1]
    else
        local foundIdx = nil
        for i = 1, #allowed do
            if allowed[i] == effectiveCur then foundIdx = i; break end
        end
        if not foundIdx then
            nextRole = allowed[1]
        elseif baseRole ~= nil then
            -- Wrap around all allowed roles so a middle baseRole (e.g. H) still visits T
            nextRole = allowed[(foundIdx % #allowed) + 1]
            if nextRole == baseRole then nextRole = nil end
        elseif foundIdx < #allowed then
            nextRole = allowed[foundIdx + 1]
        else
            nextRole = nil
        end
    end
    if nextRole ~= nil and nextRole == baseRole then
        nextRole = nil
    end
    if type(preset.roleOverrides) ~= 'table' and nextRole ~= nil then preset.roleOverrides = {} end
    if type(preset.roleOverrides) == 'table' then
        preset.roleOverrides[playerName] = nextRole
        if next(preset.roleOverrides) == nil then preset.roleOverrides = nil end
    end
    return nextRole
end

function Statics:GetRotationMemberInfo(staticOrId, playerName, presetIdx)
    local s = resolveRotationTarget(self, staticOrId)
    if type(s) ~= 'table' then return nil end
    local overrideRole = nil
    if type(s.rotations) == 'table' then
        local preset = s.rotations[tonumber(presetIdx) or 1]
        if preset and type(preset.roleOverrides) == 'table' then
            local ov = preset.roleOverrides[playerName]
            if ov == 'T' or ov == 'H' or ov == 'D' then
                overrideRole = ov
            end
        end
    end
    if type(s.roster) == 'table' then
        for _, m in ipairs(s.roster) do
            if type(m) == 'table' and m.name == playerName then
                if overrideRole and isRoleAllowedForClass(m.classFile, overrideRole) then
                    return {
                        name = m.name,
                        classFile = m.classFile,
                        role = overrideRole,
                        reserve = m.reserve,
                        baseRole = m.role,
                        isRoleOverridden = true,
                    }
                end
                return m
            end
        end
    end
    local extClass = lookupExternalClassFile(self, playerName)
    if overrideRole and not isRoleAllowedForClass(extClass, overrideRole) then
        overrideRole = nil
    end
    local role = overrideRole or ((extClass and PURE_DPS_CLASSES[extClass]) and 'D' or nil)
    if extClass or role then
        return { name = playerName, classFile = extClass, role = role, isExternal = true }
    end
    return { name = playerName, isExternal = true }
end

function Statics:SyncRotationFromRaid(staticOrId, presetIdx)
    local s = resolveRotationTarget(self, staticOrId)
    if type(s) ~= 'table' then return false, 'not_found' end
    if type(GetNumGroupMembers) ~= 'function' or type(GetRaidRosterInfo) ~= 'function' then
        return false, 'no_api'
    end
    if type(IsInRaid) ~= 'function' or not IsInRaid() then
        return false, 'not_in_raid'
    end
    local presets = self:EnsureDefaultRotation(s)
    local idx = tonumber(presetIdx) or 1
    local preset = presets and presets[idx]
    if type(preset) ~= 'table' or type(preset.groups) ~= 'table' then
        return false, 'no_preset'
    end
    if type(preset.bench) ~= 'table' then preset.bench = {} end

    local present = {}
    for g = 1, #preset.groups do
        local grp = preset.groups[g]
        if type(grp) == 'table' then
            for i = 1, #grp do
                if type(grp[i]) == 'string' and grp[i] ~= '' then
                    present[grp[i]] = true
                end
            end
        end
    end
    for i = 1, #preset.bench do
        if type(preset.bench[i]) == 'string' and preset.bench[i] ~= '' then
            present[preset.bench[i]] = true
        end
    end

    local count = GetNumGroupMembers() or 0
    local added, skipped, totalRaid = 0, 0, 0
    for i = 1, count do
        local rName, _, subgroup, _, _, classFile = GetRaidRosterInfo(i)
        if type(rName) == 'string' and rName ~= '' then
            totalRaid = totalRaid + 1
            if type(classFile) == 'string' and classFile ~= '' then
                raidClassCache[rName] = classFile
            end
            if present[rName] then
                skipped = skipped + 1
            else
                present[rName] = true
                local targetG = (type(subgroup) == 'number' and subgroup >= 1 and subgroup <= #preset.groups) and subgroup or nil
                if targetG then
                    if type(preset.groups[targetG]) ~= 'table' then preset.groups[targetG] = {} end
                    if #preset.groups[targetG] < ROTATION_GROUP_SIZE then
                        preset.groups[targetG][#preset.groups[targetG] + 1] = rName
                    else
                        preset.bench[#preset.bench + 1] = rName
                    end
                else
                    preset.bench[#preset.bench + 1] = rName
                end
                added = added + 1
            end
        end
    end
    return true, { added = added, skipped = skipped, totalRaid = totalRaid }
end

function Statics:GetRotationRoleCounts(staticOrId, presetIndex)
    local s = resolveRotationTarget(self, staticOrId)
    local counts = { T = 0, H = 0, D = 0, U = 0 }
    if type(s) ~= 'table' or type(s.rotations) ~= 'table' then return counts end
    local preset = s.rotations[presetIndex]
    if not preset or type(preset.groups) ~= 'table' then return counts end
    for _, grp in ipairs(preset.groups) do
        if type(grp) == 'table' then
            for _, name in ipairs(grp) do
                local info = self:GetRotationMemberInfo(s, name, presetIndex)
                local role = info and info.role or 'U'
                if counts[role] ~= nil then
                    counts[role] = counts[role] + 1
                else
                    counts.U = counts.U + 1
                end
            end
        end
    end
    return counts
end

local DISCORD_ROLE_TAGS = {
    T = ':shield:',
    H = ':green_heart:',
    D = ':crossed_swords:',
}

function Statics:FormatRotationDiscord(staticOrId, presetIndex)
    local s = resolveRotationTarget(self, staticOrId)
    if type(s) ~= 'table' or type(s.rotations) ~= 'table' then return '' end
    local preset = s.rotations[presetIndex]
    if not preset then return '' end
    local function fmtMember(name)
        local info = self:GetRotationMemberInfo(s, name, presetIndex)
        local tag = (info and info.role and DISCORD_ROLE_TAGS[info.role]) or ':grey_question:'
        return tag .. ' ' .. name
    end
    local lines = { string.format('**%s — %s**', T('План ротації'), tostring(preset.name or '')) }
    if type(preset.groups) == 'table' then
        for g = 1, #preset.groups do
            local grp = preset.groups[g]
            if type(grp) == 'table' and #grp > 0 then
                local items = {}
                for i = 1, #grp do items[i] = fmtMember(grp[i]) end
                lines[#lines + 1] = string.format('**%s %d:** %s', T('Група'), g, table.concat(items, ', '))
            end
        end
    end
    if type(preset.bench) == 'table' and #preset.bench > 0 then
        local items = {}
        for i = 1, #preset.bench do items[i] = fmtMember(preset.bench[i]) end
        lines[#lines + 1] = string.format('**%s:** %s', T('Запас'), table.concat(items, ', '))
    end
    return table.concat(lines, '\n')
end

function Statics:FormatRotationTSV(staticOrId, onlyPresetIdx, includeHeader)
    local s = resolveRotationTarget(self, staticOrId)
    if type(s) ~= 'table' or type(s.rotations) ~= 'table' or #s.rotations == 0 then return '' end
    local presets = s.rotations
    local pStart, pEnd = 1, #presets
    local singleMode = false
    if type(onlyPresetIdx) == 'number' and presets[onlyPresetIdx] then
        pStart, pEnd = onlyPresetIdx, onlyPresetIdx
        singleMode = true
    end
    -- Collect unique players preserving roster order, then any extra names from selected presets
    local players = {}
    local seen = {}
    local function addPlayer(name)
        if type(name) == 'string' and name ~= '' and not seen[name] then
            seen[name] = true
            players[#players + 1] = name
        end
    end
    if type(s.roster) == 'table' then
        for _, m in ipairs(s.roster) do
            if type(m) == 'table' then addPlayer(m.name) end
        end
    end
    for pIdx = pStart, pEnd do
        local p = presets[pIdx]
        if type(p) == 'table' then
            if type(p.groups) == 'table' then
                for g = 1, #p.groups do
                    if type(p.groups[g]) == 'table' then
                        for i = 1, #p.groups[g] do addPlayer(p.groups[g][i]) end
                    end
                end
            end
            if type(p.bench) == 'table' then
                for i = 1, #p.bench do addPlayer(p.bench[i]) end
            end
        end
    end
    local lines = {}
    if includeHeader ~= false then
        -- Header row (stable format regardless of client UI language so sheet templates never break)
        local hdr = { 'Гравець', 'Роль', 'Клас' }
        for pIdx = pStart, pEnd do
            hdr[#hdr + 1] = tostring(presets[pIdx].name or ('P' .. pIdx))
        end
        if not singleMode then
            hdr[#hdr + 1] = 'Запас'
        end
        lines[#lines + 1] = table.concat(hdr, '\t')
    end
    local roleMap = { T = 'Танк', H = 'Лікар', D = 'DPS' }
    for _, name in ipairs(players) do
        local info = self:GetRotationMemberInfo(s, name)
        local roleLabel = (info and roleMap[info.role]) or '—'
        local classFile = (info and type(info.classFile) == 'string' and info.classFile ~= '') and info.classFile or '—'
        local row = { name, roleLabel, classFile }
        local benchTotal = 0
        for pIdx = pStart, pEnd do
            local p = presets[pIdx]
            local cell = '—'
            if type(p.groups) == 'table' then
                for g = 1, #p.groups do
                    local grp = p.groups[g]
                    if type(grp) == 'table' then
                        for i = 1, #grp do
                            if grp[i] == name then
                                cell = 'Г' .. tostring(g)
                                break
                            end
                        end
                    end
                    if cell ~= '—' then break end
                end
            end
            if cell == '—' and type(p.bench) == 'table' then
                for i = 1, #p.bench do
                    if p.bench[i] == name then
                        cell = 'Запас'
                        benchTotal = benchTotal + 1
                        break
                    end
                end
            end
            row[#row + 1] = cell
        end
        if not singleMode then
            row[#row + 1] = string.format('%d/%d', benchTotal, #presets)
        end
        lines[#lines + 1] = table.concat(row, '\t')
    end
    return table.concat(lines, '\n')
end

local function splitTabLine(line)
    local fields = {}
    local start = 1
    local len = #line
    while true do
        local pos = string.find(line, '\t', start, true)
        if not pos then
            fields[#fields + 1] = string.sub(line, start, len)
            break
        end
        fields[#fields + 1] = string.sub(line, start, pos - 1)
        start = pos + 1
    end
    return fields
end

local function trimSpaces(s)
    if type(s) ~= 'string' then return '' end
    return (s:gsub('^%s+', ''):gsub('%s+$', ''))
end

local SUMMARY_HEADERS = {
    ['запас'] = true,
    ['Запас'] = true,
    ['ЗАПАС'] = true,
    ['всього запас'] = true,
    ['Всього запас'] = true,
    ['запас (tsv)'] = true,
    ['Запас (TSV)'] = true,
    ['в основі'] = true,
    ['В основі'] = true,
    ['bench'] = true,
    ['main'] = true,
    ['total'] = true,
}

local function isSkipHeader(h)
    local trimmed = trimSpaces(h)
    if trimmed == '' then return true end
    return SUMMARY_HEADERS[trimmed] == true or SUMMARY_HEADERS[string.lower(trimmed)] == true
end

function Statics:ImportRotationTSV(staticOrId, tsvText)
    local s = resolveRotationTarget(self, staticOrId)
    if type(s) ~= 'table' then return false, 'not_found' end
    if type(tsvText) ~= 'string' or trimSpaces(tsvText) == '' then
        return false, 'empty_input'
    end

    local lines = {}
    local normalized = tsvText:gsub('\r\n', '\n'):gsub('\r', '\n')
    for line in string.gmatch(normalized .. '\n', '([^\n]*)\n') do
        if trimSpaces(line) ~= '' then
            lines[#lines + 1] = line
        end
    end
    if #lines < 2 then return false, 'no_rows' end

    -- Fallback parser for WoW EditBox pastes where literal TABs are converted into spaces
    if not string.find(lines[1], '\t', 1, true) then
        local hdrLine = trimSpaces(lines[1])
        local bossName = hdrLine:match('^Гравець%s+Роль%s+Клас%s+(.+)$')
            or hdrLine:match('^Player%s+Role%s+Class%s+(.+)$')
            or hdrLine:match('^Гравець%s+Роль%s+(.+)$')
            or hdrLine:match('^Player%s+Role%s+(.+)$')
        if not bossName then return false, 'bad_header' end
        -- Strip trailing summary headers if pasted
        bossName = trimSpaces(bossName)
        bossName = bossName:gsub('%s+Запас%s*%(TSV%)%s*$', '')
        bossName = bossName:gsub('%s+В%s+основі%s*$', '')
        bossName = bossName:gsub('%s+Всього%s+запас%s*$', '')
        bossName = bossName:gsub('%s+Запас%s*$', '')
        bossName = bossName:gsub('%s+Bench%s*$', '')
        bossName = bossName:gsub('%s+[Mm]ain%s*$', '')
        bossName = bossName:gsub('%s+[Tt]otal%s*$', '')
        bossName = sanitizeSingleLineUtf8(trimSpaces(bossName), ROTATION_NAME_MAX_BYTES)
        if bossName == '' then return false, 'no_bosses' end

        local gCount = targetGroupCount(s)
        local groups = {}
        for g = 1, gCount do groups[g] = {} end
        local incoming = {
            id = 'rot-' .. tostring(nowTime()) .. '-' .. tostring(math.random(100, 999)),
            name = bossName,
            groups = groups,
            bench = {},
        }
        local importedCount = 0
        for r = 2, #lines do
            local rowLine = trimSpaces(lines[r])
            local namePart, assignPart
            -- Match trailing role + optional class + assignment token
            namePart, assignPart = rowLine:match('^(.-)%s+Танк%s+%S+%s+(%S+)$')
            if not namePart then namePart, assignPart = rowLine:match('^(.-)%s+Лікар%s+%S+%s+(%S+)$') end
            if not namePart then namePart, assignPart = rowLine:match('^(.-)%s+DPS%s+%S+%s+(%S+)$') end
            if not namePart then namePart, assignPart = rowLine:match('^(.-)%s+Tank%s+%S+%s+(%S+)$') end
            if not namePart then namePart, assignPart = rowLine:match('^(.-)%s+Healer%s+%S+%s+(%S+)$') end
            if namePart and assignPart then
                local pName = trimSpaces(namePart)
                local cell = trimSpaces(assignPart)
                local low = string.lower(cell)
                if pName ~= '' then
                    importedCount = importedCount + 1
                    if cell == 'Запас' or cell == 'запас' or low == 'bench' then
                        incoming.bench[#incoming.bench + 1] = pName
                    else
                        local gNum = tonumber(cell:match('^Г(%d+)$') or cell:match('^[Gg](%d+)$'))
                        if gNum and gNum >= 1 and gNum <= 8 then
                            while #incoming.groups < gNum do
                                incoming.groups[#incoming.groups + 1] = {}
                            end
                            if #incoming.groups[gNum] < ROTATION_GROUP_SIZE then
                                incoming.groups[gNum][#incoming.groups[gNum] + 1] = pName
                            else
                                incoming.bench[#incoming.bench + 1] = pName
                            end
                        end
                    end
                end
            end
        end
        if importedCount == 0 then return false, 'no_players' end
        if #incoming.bench == 0 then
            local anyG = false
            for g = 1, #incoming.groups do if #incoming.groups[g] > 0 then anyG = true break end end
            if not anyG then return false, 'no_assignments' end
        end
        -- Merge/update by boss name just like single-boss TSV import
        if type(s.rotations) ~= 'table' then s.rotations = {} end
        local targetIdx = nil
        for i = 1, #s.rotations do
            if s.rotations[i] and s.rotations[i].name == incoming.name then
                targetIdx = i
                break
            end
        end
        if targetIdx then
            s.rotations[targetIdx] = incoming
        elseif #s.rotations < ROTATION_MAX_PRESETS then
            s.rotations[#s.rotations + 1] = incoming
            targetIdx = #s.rotations
        else
            return false, 'limit_reached'
        end
        return true, 1, importedCount, targetIdx
    end

    local header = splitTabLine(lines[1])
    if #header < 3 then return false, 'bad_header' end

    -- Detect boss columns (skip Гравець/Player, Роль/Role, Клас/Class, and trailing summary/formula columns)
    local bossStartCol = 3
    local col3Trim = trimSpaces(header[3] or '')
    local col3Low = string.lower(col3Trim)
    if col3Trim == 'Клас' or col3Trim == 'клас' or col3Low == 'class' then
        bossStartCol = 4
    end

    local bossCols = {}
    for cIdx = bossStartCol, #header do
        local title = sanitizeSingleLineUtf8(trimSpaces(header[cIdx]), ROTATION_NAME_MAX_BYTES)
        if not isSkipHeader(title) then
            bossCols[#bossCols + 1] = { col = cIdx, name = title }
            if #bossCols >= ROTATION_MAX_PRESETS then break end
        end
    end
    if #bossCols == 0 then return false, 'no_bosses' end

    local gCount = targetGroupCount(s)
    local newPresets = {}
    for b = 1, #bossCols do
        local groups = {}
        for g = 1, gCount do groups[g] = {} end
        newPresets[b] = {
            id = 'rot-' .. tostring(nowTime()) .. '-' .. tostring(b) .. '-' .. tostring(math.random(100, 999)),
            name = bossCols[b].name,
            groups = groups,
            bench = {},
        }
    end

    local importedPlayers = 0
    for r = 2, #lines do
        local cols = splitTabLine(lines[r])
        local pName = trimSpaces(cols[1] or '')
        if pName ~= '' then
            importedPlayers = importedPlayers + 1
            for b = 1, #bossCols do
                local preset = newPresets[b]
                local cell = trimSpaces(cols[bossCols[b].col] or '')
                local low = string.lower(cell)
                if cell == 'Запас' or cell == 'запас' or low == 'bench' then
                    preset.bench[#preset.bench + 1] = pName
                else
                    local gNum = tonumber(cell:match('^Г(%d+)$') or cell:match('^[Gg](%d+)$'))
                    if gNum and gNum >= 1 and gNum <= 8 then
                        -- Expand preset groups if a larger group number appears in TSV
                        while #preset.groups < gNum do
                            preset.groups[#preset.groups + 1] = {}
                        end
                        if #preset.groups[gNum] < ROTATION_GROUP_SIZE then
                            preset.groups[gNum][#preset.groups[gNum] + 1] = pName
                        else
                            preset.bench[#preset.bench + 1] = pName
                        end
                    end
                end
            end
        end
    end

    if importedPlayers == 0 then return false, 'no_players' end
    -- Skip completely empty boss columns so RLs can leave unchanged bosses blank and import only the ones they assigned
    local nonEmptyPresets = {}
    for b = 1, #newPresets do
        local p = newPresets[b]
        local hasAny = (#p.bench > 0)
        if not hasAny then
            for g = 1, #p.groups do
                if #p.groups[g] > 0 then
                    hasAny = true
                    break
                end
            end
        end
        if hasAny then
            nonEmptyPresets[#nonEmptyPresets + 1] = p
        end
    end
    if #nonEmptyPresets == 0 then return false, 'no_assignments' end
    -- When importing a single boss column (A:D from Матриця), merge/update by name instead of wiping other presets
    if #nonEmptyPresets == 1 and type(s.rotations) == 'table' and #s.rotations > 0 then
        local incoming = nonEmptyPresets[1]
        local targetIdx = nil
        for i = 1, #s.rotations do
            if s.rotations[i] and s.rotations[i].name == incoming.name then
                targetIdx = i
                break
            end
        end
        if targetIdx then
            s.rotations[targetIdx] = incoming
        elseif #s.rotations < ROTATION_MAX_PRESETS then
            s.rotations[#s.rotations + 1] = incoming
            targetIdx = #s.rotations
        else
            return false, 'limit_reached'
        end
        return true, 1, importedPlayers, targetIdx
    end
    s.rotations = nonEmptyPresets
    return true, #nonEmptyPresets, importedPlayers, 1
end

-- Live raid subgroup application for rotation presets (uses verified WoW Forever APIs)
local ROTATION_APPLY_MAX_STEPS = 45
local ROTATION_APPLY_TIMEOUT = 15
local activeApplyJob = nil
local applyFrame = nil

local function buildDesiredSubgroups(preset)
    local desired = {}
    local assignedCounts = { 0, 0, 0, 0, 0, 0, 0, 0 }
    if type(preset) ~= 'table' or type(preset.groups) ~= 'table' then return desired end
    local mainGroupCount = math.min(#preset.groups, 8)
    for g = 1, mainGroupCount do
        local grp = preset.groups[g]
        if type(grp) == 'table' then
            for s = 1, 5 do
                local name = grp[s]
                if type(name) == 'string' and name ~= '' and desired[name] == nil then
                    desired[name] = g
                    assignedCounts[g] = assignedCounts[g] + 1
                end
            end
        end
    end
    -- Place benched players into trailing raid groups (G8 -> G7 -> ...) without touching main groups
    if type(preset.bench) == 'table' and mainGroupCount < 8 then
        local minBenchGroup = mainGroupCount + 1
        for i = 1, #preset.bench do
            local name = preset.bench[i]
            if type(name) == 'string' and name ~= '' and desired[name] == nil then
                for bg = 8, minBenchGroup, -1 do
                    if assignedCounts[bg] < 5 then
                        desired[name] = bg
                        assignedCounts[bg] = assignedCounts[bg] + 1
                        break
                    end
                end
            end
        end
    end
    return desired
end

local function readCurrentRaidRoster()
    local list = {}
    local byName = {}
    if type(GetNumGroupMembers) ~= 'function' or type(GetRaidRosterInfo) ~= 'function' then
        return list, byName
    end
    local count = GetNumGroupMembers() or 0
    for i = 1, count do
        local name, _, subgroup = GetRaidRosterInfo(i)
        if type(name) == 'string' and name ~= '' and type(subgroup) == 'number' and subgroup >= 1 and subgroup <= 8 then
            local entry = { index = i, name = name, subgroup = subgroup }
            list[#list + 1] = entry
            byName[name] = entry
        end
    end
    return list, byName
end

local function computeNextRaidMove(roster, desired)
    local groupCounts = { 0, 0, 0, 0, 0, 0, 0, 0 }
    local inGroup = { {}, {}, {}, {}, {}, {}, {}, {} }
    for _, entry in ipairs(roster) do
        local sg = entry.subgroup
        if sg >= 1 and sg <= 8 then
            groupCounts[sg] = groupCounts[sg] + 1
            inGroup[sg][#inGroup[sg] + 1] = entry
        end
    end

    -- Pass 1: move any misplaced player directly into an open slot in their target group.
    for _, entry in ipairs(roster) do
        local target = desired[entry.name]
        if target and target ~= entry.subgroup and groupCounts[target] < 5 then
            return {
                kind = 'set',
                index = entry.index,
                subgroup = target,
                name = entry.name,
            }
        end
    end

    -- Pass 2: target group is full; swap with someone in target who doesn't belong there.
    for _, entry in ipairs(roster) do
        local target = desired[entry.name]
        if target and target ~= entry.subgroup then
            local fallback = nil
            for _, other in ipairs(inGroup[target]) do
                local otherTarget = desired[other.name]
                if otherTarget ~= target then
                    if otherTarget == entry.subgroup then
                        return {
                            kind = 'swap',
                            index1 = entry.index,
                            index2 = other.index,
                            name1 = entry.name,
                            name2 = other.name,
                            subgroup = target,
                        }
                    end
                    if not fallback then fallback = other end
                end
            end
            if fallback then
                return {
                    kind = 'swap',
                    index1 = entry.index,
                    index2 = fallback.index,
                    name1 = entry.name,
                    name2 = fallback.name,
                    subgroup = target,
                }
            end
        end
    end

    return nil
end

local function finishApplyJob(reason)
    local job = activeApplyJob
    activeApplyJob = nil
    if applyFrame then
        if type(applyFrame.UnregisterAllEvents) == 'function' then
            pcall(applyFrame.UnregisterAllEvents, applyFrame)
        end
        if type(applyFrame.Hide) == 'function' then
            applyFrame:Hide()
        end
    end
    if not job then return end
    if type(job.onDone) == 'function' then
        pcall(job.onDone, reason, job)
    end
end

local function pumpApplyRotation()
    local job = activeApplyJob
    if not job then return end
    if type(InCombatLockdown) == 'function' and InCombatLockdown() then
        finishApplyJob('combat')
        return
    end
    if type(IsInRaid) ~= 'function' or not IsInRaid() then
        finishApplyJob('not_in_raid')
        return
    end
    if not canLeadInvites() then
        finishApplyJob('no_permission')
        return
    end
    if job.expires and type(GetTime) == 'function' and GetTime() > job.expires then
        finishApplyJob('timeout')
        return
    end
    if job.movesDone >= ROTATION_APPLY_MAX_STEPS then
        finishApplyJob('limit')
        return
    end

    local roster = readCurrentRaidRoster()
    local move = computeNextRaidMove(roster, job.desired)
    if not move then
        finishApplyJob('done')
        return
    end

    local ok, err
    if move.kind == 'set' then
        ok, err = pcall(SetRaidSubgroup, move.index, move.subgroup)
    else
        ok, err = pcall(SwapRaidSubgroup, move.index1, move.index2)
    end
    if not ok or err == false then
        finishApplyJob('api_error')
        return
    end
    job.movesDone = job.movesDone + 1
end

local function ensureApplyFrame()
    if applyFrame then return applyFrame end
    if type(CreateFrame) ~= 'function' then return nil end
    applyFrame = CreateFrame('Frame')
    if type(applyFrame.Hide) == 'function' then applyFrame:Hide() end
    applyFrame:SetScript('OnEvent', function(_, event)
        if not activeApplyJob then
            if type(applyFrame.UnregisterAllEvents) == 'function' then pcall(applyFrame.UnregisterAllEvents, applyFrame) end
            if type(applyFrame.Hide) == 'function' then applyFrame:Hide() end
            return
        end
        if event == 'PLAYER_REGEN_DISABLED' then
            finishApplyJob('combat')
        elseif event == 'GROUP_ROSTER_UPDATE' then
            pumpApplyRotation()
        end
    end)
    return applyFrame
end

function Statics:IsApplyingRotation()
    return activeApplyJob ~= nil
end

function Statics:CancelApplyRotation()
    if not activeApplyJob then return false end
    finishApplyJob('cancelled')
    return true
end

function Statics:CanApplyRotation()
    if type(GetRaidRosterInfo) ~= 'function' or type(SetRaidSubgroup) ~= 'function' or type(SwapRaidSubgroup) ~= 'function' then
        return false, 'no_api'
    end
    if type(IsInRaid) ~= 'function' or not IsInRaid() then
        return false, 'not_in_raid'
    end
    if not canLeadInvites() then
        return false, 'no_permission'
    end
    if type(InCombatLockdown) == 'function' and InCombatLockdown() then
        return false, 'combat'
    end
    return true
end

function Statics:ApplyRotationPreset(staticOrId, presetIdx, onDone)
    local s = type(staticOrId) == 'table' and staticOrId or self:GetStatic(staticOrId)
    if type(s) ~= 'table' or type(s.rotations) ~= 'table' then
        return false, 'no_preset'
    end
    local idx = tonumber(presetIdx) or 1
    local preset = s.rotations[idx]
    if type(preset) ~= 'table' or type(preset.groups) ~= 'table' then
        return false, 'no_preset'
    end
    local canApply, reason = self:CanApplyRotation()
    if not canApply then
        return false, reason
    end
    if activeApplyJob then
        finishApplyJob('replaced')
    end

    local desired = buildDesiredSubgroups(preset)
    local roster, byName = readCurrentRaidRoster()
    local missing = {}
    for name in pairs(desired) do
        if not byName[name] then missing[#missing + 1] = name end
    end
    table.sort(missing)

    local firstMove = computeNextRaidMove(roster, desired)
    if not firstMove then
        return true, { movesDone = 0, missing = missing, presetName = preset.name or '', alreadyAligned = true }
    end

    local now = type(GetTime) == 'function' and GetTime() or 0
    local job = {
        desired = desired,
        missing = missing,
        presetName = preset.name or '',
        movesDone = 0,
        expires = now > 0 and (now + ROTATION_APPLY_TIMEOUT) or nil,
        onDone = onDone,
    }
    activeApplyJob = job
    local f = ensureApplyFrame()
    if f then
        if type(f.RegisterEvent) == 'function' then
            pcall(f.RegisterEvent, f, 'GROUP_ROSTER_UPDATE')
            pcall(f.RegisterEvent, f, 'PLAYER_REGEN_DISABLED')
        end
        if type(f.Show) == 'function' then f:Show() end
    end
    if C_Timer and type(C_Timer.After) == 'function' then
        C_Timer.After(ROTATION_APPLY_TIMEOUT, function()
            if activeApplyJob == job then
                finishApplyJob('timeout')
            end
        end)
    end
    pumpApplyRotation()
    return true, { movesDone = job.movesDone, missing = missing, presetName = job.presetName, started = (activeApplyJob == job) }
end
