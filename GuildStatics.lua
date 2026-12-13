-- Guild Statics domain logic, validation, SavedVariables storage, and GUILD/WHISPER sync.
OldKraken = OldKraken or {}
local T = OldKraken.Translate or function(text) return text end

local Statics = {}
OldKraken.GuildStatics = Statics

local comm = OldKraken.Communication
local codec = OldKraken.GroupFinder

local MAX_STATICS = 100
local MAX_ROSTER = 40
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
local lastSyncReplyAt = -10
local pendingStaticRelays = {}
local pendingUnknownSyncSenders = {}
local nextApplicationAttempt = {}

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
    if scopeKey ~= key then
        pendingStaticRelays = {}
        pendingUnknownSyncSenders = {}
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

local function cloneRoster(roster)
    local out = {}
    if type(roster) ~= 'table' then return out end
    for i = 1, math.min(#roster, MAX_ROSTER) do
        local m = roster[i]
        if type(m) == 'table' and validText(m.name, 1, 64) and VALID_ROLES[m.role] then
            local cf = validText(m.classFile, 1, 24) and m.classFile or 'WARRIOR'
            out[#out + 1] = {
                name = m.name,
                classFile = cf,
                role = m.role,
                reserve = m.reserve == true and true or nil,
            }
        end
    end
    return out
end

local function encodeStatic(s)
    if type(s) ~= 'table' then return nil end
    local roster = s.roster or {}
    local count = math.min(#roster, MAX_ROSTER)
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
    if #payload > 2560 then return nil end
    return payload
end

local function decodeStatic(payload)
    local fields = codec._unpackFields(payload, 18 + MAX_ROSTER * 3)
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
    if not rosterCount or rosterCount < 0 or rosterCount > MAX_ROSTER or math.floor(rosterCount) ~= rosterCount then return nil end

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

local function isMemberOnline(name)
    if type(name) ~= 'string' or name == '' then return false end
    if identity and name == identity then return true end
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
    local rosterFull = #(s.roster or {}) >= MAX_ROSTER
    for _, myApp in pairs(storage.myApps) do
        if myApp.staticId == s.id and myApp.status == 'accepted' and not Statics:IsInRoster(s.id, myApp.applicant) then
            if wasInRoster[myApp.applicant] or not rosterFull then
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
    if (now - lastSyncReplyAt) < 10 then return end
    if #(comm.queue or {}) > 8 then return end
    lastSyncReplyAt = now
    for _, s in pairs(storage.items) do
        if s.rl == identity then
            local p = encodeStatic(s)
            if p then comm:SendProtocol('STSYNC', p) end
        elseif not s.relayed and C_Timer and type(C_Timer.After) == 'function' and not pendingStaticRelays[s.id] then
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
            C_Timer.After(math.random(2, 15), relay)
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

local function applyIncomingResponse(sender, payload)
    if not ensureStorage() then return end
    local fields = codec._unpackFields(payload, 5)
    if not fields or #fields ~= 5 then return end
    local appId, staticId, applicant, decision, updatedAt =
        fields[1], fields[2], fields[3], fields[4], tonumber(fields[5])
    if not validText(appId, 1, 32) or not validText(staticId, 1, 32) or not validText(applicant, 1, 64) then return end
    if decision ~= 'accepted' and decision ~= 'rejected' then return end
    if not updatedAt or updatedAt < 0 then return end
    if decision == 'accepted' and not isStaticIngressAllowed(sender) then return end

    local s = storage.items[staticId]
    if not s or sender ~= s.rl then return end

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
    comm:RegisterHandler('STRESP', function(sender, _, payload) applyIncomingResponse(sender, payload) end)
end

if type(OldKraken.On) == 'function' then
    OldKraken:On('COMM_WHISPER_DROPPED', function(kind, target, _, dropID)
        if kind ~= 'STAPP' or not ensureStorage() then return end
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
    local target = nil
    for _, m in ipairs(s.roster or {}) do
        if m.name == memberName then
            target = m
            break
        end
    end
    if not target then return false, 'not_found' end
    local wantReserve = (inReserve == true)
    local wasReserve = (target.reserve == true)
    if wasReserve == wantReserve then return true end
    if not wantReserve then
        local mainCount = self:GetRosterCounts(s)
        if mainCount >= (tonumber(s.size) or 20) then
            return false, 'main_full'
        end
    end
    target.reserve = wantReserve and true or nil
    if type(s.needs) ~= 'table' then
        s.needs = { T = 0, H = 0, D = 0 }
    end
    local role = target.role
    if VALID_ROLES[role] then
        if wantReserve then
            local size = tonumber(s.size) or 20
            local otherSum = 0
            for _, k in ipairs({ 'T', 'H', 'D' }) do
                if k ~= role then otherSum = otherSum + (tonumber(s.needs[k]) or 0) end
            end
            local maxForThis = math.max(0, size - otherSum)
            s.needs[role] = math.min(maxForThis, (tonumber(s.needs[role]) or 0) + 1)
        else
            s.needs[role] = math.max(0, (tonumber(s.needs[role]) or 0) - 1)
        end
    end
    s.rev = (s.rev or 1) + 1
    s.updatedAt = nowTime()
    local payload = encodeStatic(s)
    if payload and comm and comm.ready then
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
        roster = existing and cloneRoster(existing.roster) or cloneRoster(data.roster),
        rev = existing and ((existing.rev or 1) + 1) or 1,
        updatedAt = now,
    }

    local payload = encodeStatic(s)
    if not payload then return nil, 'too_large' end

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
    local removed = false
    for i = #s.roster, 1, -1 do
        if s.roster[i].name == memberName then
            table.remove(s.roster, i)
            removed = true
            break
        end
    end
    if not removed then return false, 'not_found' end
    local now = nowTime()
    for appId, app in pairs(storage.inboxApps) do
        if app.staticId == staticId and app.applicant == memberName and app.status == 'accepted' then
            storage.inboxApps[appId] = nil
        end
    end
    markRemovedFromRoster(staticId, s.name, memberName, now)
    s.rev = (s.rev or 1) + 1
    s.updatedAt = now
    local payload = encodeStatic(s)
    if payload and comm and comm.ready then
        comm:SendProtocol('STUPD', payload)
    end
    fireChanged()
    return true
end

local function sendPendingApplication(app)
    if not app or app.status ~= 'pending' or app.origin ~= identity or not comm or not comm.ready then return false end
    local s = storage.items[app.staticId]
    if not s or s.relayed or s.rl ~= app.rl or not isMemberOnline(s.rl) then return false end
    local payload = codec._pack({app.id, app.staticId, app.applicant, app.classFile,
        tostring(app.level), app.role, app.attendance, app.note or '', tostring(app.createdAt)})
    local ok, commId = comm:SendProtocol('STAPP', payload, s.rl)
    if ok then app.commId = commId; app.delivery = 'sent' end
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

    local myApp = {
        id = appId,
        staticId = staticId,
        staticName = s.name,
        rl = s.rl,
        applicant = applicant,
        classFile = classFile,
        level = level,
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

    if decision == 'accepted' then
        local mainCount = self:GetRosterCounts(s)
        local isReserve = (app.attendance == 'reserve') or (mainCount >= (tonumber(s.size) or 20))
        local addedToRoster = false
        if not self:IsInRoster(s.id, app.applicant) and #s.roster < MAX_ROSTER then
            s.roster[#s.roster + 1] = {
                name = app.applicant,
                classFile = app.classFile,
                role = app.role,
                reserve = isReserve and true or nil,
            }
            addedToRoster = true
        end
        if addedToRoster and not isReserve and (s.needs[app.role] or 0) > 0 then
            s.needs[app.role] = s.needs[app.role] - 1
        end
        s.rev = (s.rev or 1) + 1
        s.updatedAt = now
        local spayload = encodeStatic(s)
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
        if (s.needs.H or 0) > 0 then parts[#parts + 1] = T('Хіл') .. ' ' .. s.needs.H end
        if (s.needs.D or 0) > 0 then parts[#parts + 1] = T('ДД') .. ' ' .. s.needs.D end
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

local function isInvitableMember(s, name)
    return isInStaticRoster(s, name)
        and identity ~= nil
        and name ~= identity
        and isMemberOnline(name)
        and not alreadyGrouped(name)
end

function Statics:HasInvitableMembers(staticId)
    if not ensureStorage() or not identity or type(staticId) ~= 'string' then return false end
    local s = storage.items[staticId]
    if not s or s.rl ~= identity or type(s.roster) ~= 'table' then return false end
    for _, m in ipairs(s.roster) do
        if m.reserve ~= true and m.name and m.name ~= identity and isMemberOnline(m.name) and not alreadyGrouped(m.name) then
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
    local seen = {}
    for _, m in ipairs(s.roster) do
        local name = m.name
        if m.reserve ~= true and name and not seen[name] and name ~= identity and isMemberOnline(name) and not alreadyGrouped(name) then
            seen[name] = true
            out[#out + 1] = name
        end
    end
    return out
end

local function hasRemainingInvitable(s, job)
    for i = job.index, #job.names do
        if isInvitableMember(s, job.names[i]) then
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
    if not hasRemainingInvitable(s, job) then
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
        if isInvitableMember(s, name) then
            local invite = C_PartyInfo and C_PartyInfo.InviteUnit or InviteUnit
            if type(invite) ~= 'function' then
                inviteJob = nil
                chatError(T('Old Kraken: API запрошень недоступний.'))
                return
            end
            local ok, result = pcall(invite, name)
            if not ok or result == false then
                inviteJob = nil
                chatError(T('Old Kraken: не вдалося надіслати запрошення в рейд.'))
                return
            end
            if not inRaid then job.sentSolo = job.sentSolo + 1 end
            if not hasRemainingInvitable(s, job) then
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
    local added = 0
    for _, m in ipairs(s.roster or {}) do
        local name = m.name
        if name and isInvitableMember(s, name) and not inviteJob.seen[name] then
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
