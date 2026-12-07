-- GuildRosterAlts.lua — account-level Main/Alt linking and guild-scoped cache/sync.

local Alts = {}
OldKraken.GuildRosterAlts = Alts

local MAX_ALTS = 20
local MAX_GROUPS = 500
-- Peers accept epochs up to +24h; local bumps stay within +1h so up to 23h of peer clock lag is tolerated.
local MAX_LOCAL_EPOCH_SKEW = 3600
local MAX_FUTURE_EPOCH_SKEW = 86400
local MAX_SEQ = 999999999999
local QUERY_REPLY_COOLDOWN = 5
local QUERY_CACHE_TTL = 60
local MAX_QUERY_CACHE = 128
local BROADCAST_COOLDOWN = 15

local connected = false
local queriedScopes = {}
local lastBroadcastByScope = {}
local queryReplyBySender = {}

local function stripRealm(name)
    if type(name) ~= 'string' or name == '' then return nil end
    local dash = string.find(name, '-', 1, true)
    if dash then name = string.sub(name, 1, dash - 1) end
    if name == '' then return nil end
    return name
end

local function isValidCharName(name)
    return type(name) == 'string' and name ~= '' and #name <= 48 and not string.find(name, '[%^%,%|%c]')
end

local function currentGuildName()
    if type(GetGuildInfo) ~= 'function' then return nil end
    local guild = GetGuildInfo('player')
    if type(guild) ~= 'string' or guild == '' then return nil end
    return guild
end

local function currentScopeKey()
    local guild = currentGuildName()
    if not guild then return nil end
    local realm = nil
    if OldKraken.Database and type(OldKraken.Database.GetRealmScope) == 'function' then
        realm = OldKraken.Database:GetRealmScope()
    else
        realm = 'Forever'
    end
    if type(realm) ~= 'string' or realm == '' then return nil end
    return realm .. '\001' .. guild
end

local function currentPlayerName()
    if type(UnitName) ~= 'function' then return nil end
    local first, second = UnitName('player')
    if type(first) ~= 'string' or first == '' then return nil end
    local realm = type(GetRealmName) == 'function' and GetRealmName() or nil
    if type(second) == 'string' and second ~= '' and second ~= realm then
        return stripRealm(first .. ' ' .. second)
    end
    return stripRealm(first)
end

local function nowServerTime()
    return type(GetServerTime) == 'function' and GetServerTime() or os.time()
end

local function compareOrder(e1, s1, m1, e2, s2, m2)
    e1, s1, m1 = tonumber(e1) or 0, tonumber(s1) or 0, m1 or ''
    e2, s2, m2 = tonumber(e2) or 0, tonumber(s2) or 0, m2 or ''
    if e1 ~= e2 then return e1 > e2 and 1 or -1 end
    if s1 ~= s2 then return s1 > s2 and 1 or -1 end
    if m1 ~= m2 then return m1 > m2 and 1 or -1 end
    return 0
end

local function ensureScopeBucket(createIfMissing)
    local key = currentScopeKey()
    local db = OldKraken.DB
    if not key or type(db) ~= 'table' then return nil, nil end
    if type(db.roster) ~= 'table' then
        if not createIfMissing then return nil, key end
        db.roster = {}
    end
    if type(db.roster.altLinks) ~= 'table' then
        if not createIfMissing then return nil, key end
        db.roster.altLinks = {}
    end
    local bucket = db.roster.altLinks[key]
    if type(bucket) ~= 'table' then
        if not createIfMissing then return nil, key end
        bucket = { own = { epoch = 0, seq = 0, mainExplicit = false, chars = {} }, groups = {}, owners = {} }
        db.roster.altLinks[key] = bucket
    end
    if type(bucket.own) ~= 'table' then
        bucket.own = { epoch = 0, seq = 0, mainExplicit = false, chars = {} }
    end
    if type(bucket.own.chars) ~= 'table' then bucket.own.chars = {} end
    if type(bucket.groups) ~= 'table' then bucket.groups = {} end
    if type(bucket.owners) ~= 'table' then bucket.owners = {} end
    return bucket, key
end

local function hasMember(list, name)
    if type(list) ~= 'table' or not name then return false end
    for i = 1, #list do
        if list[i] == name then return true end
    end
    return false
end

local function countMapEntries(tbl)
    local n = 0
    for _ in pairs(tbl) do n = n + 1 end
    return n
end

local function clearOwnersForGroup(owners, targetMain)
    if type(owners) ~= 'table' or not targetMain then return end
    for charName, rec in pairs(owners) do
        if type(rec) ~= 'table' or rec.main == targetMain then
            owners[charName] = nil
        end
    end
end

local function setOwnersForGroup(owners, main, epoch, seq, members)
    for i = 1, #members do
        owners[members[i]] = { main = main, epoch = epoch, seq = seq }
    end
end

local function pruneOldestGroup(bucket)
    local groups = bucket.groups
    local oldestKey, oldestTime = nil, nil
    for k, g in pairs(groups) do
        local ts = type(g) == 'table' and (tonumber(g.updatedAt) or 0) or 0
        if not oldestTime or ts < oldestTime then
            oldestKey, oldestTime = k, ts
        end
    end
    if oldestKey then
        groups[oldestKey] = nil
        clearOwnersForGroup(bucket.owners, oldestKey)
    end
end

local function maxKnownOrderForChars(bucket, chars)
    local maxEpoch = tonumber(bucket.own and bucket.own.epoch) or 0
    local maxSeq = tonumber(bucket.own and bucket.own.seq) or 0
    if type(chars) == 'table' and type(bucket.owners) == 'table' then
        for name in pairs(chars) do
            local rec = bucket.owners[name]
            if type(rec) == 'table' then
                local re = tonumber(rec.epoch) or 0
                local rs = tonumber(rec.seq) or 0
                if re > maxEpoch then
                    maxEpoch, maxSeq = re, rs
                elseif re == maxEpoch and rs > maxSeq then
                    maxSeq = rs
                end
            end
        end
    end
    return maxEpoch, maxSeq
end

local function nextOwnOrderForNewMain(bucket, chars)
    local now = nowServerTime()
    local maxEp, maxSeq = maxKnownOrderForChars(bucket, chars)
    if maxEp > (now + MAX_FUTURE_EPOCH_SKEW) then
        return nil, nil
    end
    if maxEp >= (now + MAX_LOCAL_EPOCH_SKEW) then
        if maxSeq >= MAX_SEQ then
            return nil, nil
        end
        return maxEp, maxSeq + 1
    end
    if maxEp >= now then
        return maxEp + 1, 1
    end
    return now, 1
end

local function pickAutoMain(chars, currentMain)
    local bestName, bestLevel = nil, -1
    for name, info in pairs(chars) do
        if isValidCharName(name) and type(info) == 'table' then
            local lvl = tonumber(info.level) or 0
            if lvl > bestLevel then
                bestName, bestLevel = name, lvl
            elseif lvl == bestLevel then
                if name == currentMain then
                    bestName = name
                elseif bestName ~= currentMain and name < bestName then
                    bestName = name
                end
            end
        end
    end
    return bestName
end

local function buildOwnMemberList(own)
    local main = own and own.main
    if not isValidCharName(main) then return {} end
    local rest = {}
    for name in pairs(own.chars) do
        if isValidCharName(name) and name ~= main then
            rest[#rest + 1] = name
        end
    end
    table.sort(rest, function(a, b)
        local la = tonumber(own.chars[a] and own.chars[a].level) or 0
        local lb = tonumber(own.chars[b] and own.chars[b].level) or 0
        if la ~= lb then return la > lb end
        return a < b
    end)
    local result = { main }
    for i = 1, #rest do
        if #result >= MAX_ALTS then break end
        result[#result + 1] = rest[i]
    end
    return result
end

local function serializeGroup(main, epoch, seq, members)
    return main .. '^' .. string.format('%.0f', epoch) .. '^' .. string.format('%.0f', seq) .. '^' .. table.concat(members, ',')
end

local function parseGroupPayload(payload)
    if type(payload) ~= 'string' or payload == '' then return nil end
    local main, epochStr, seqStr, csv = string.match(payload, '^([^%^]+)%^([^%^]+)%^([^%^]+)%^(.+)$')
    if not isValidCharName(main) or not epochStr or not seqStr or not csv then return nil end
    if not string.match(epochStr, '^%d+$') or not string.match(seqStr, '^%d+$') then return nil end
    local epoch = tonumber(epochStr)
    local seq = tonumber(seqStr)
    if not epoch or epoch < 1 or epoch > 999999999999 then return nil end
    if not seq or seq < 1 or seq > 999999999999 then return nil end
    if string.sub(csv, 1, 1) == ',' or string.sub(csv, -1) == ',' or string.find(csv, ',,', 1, true) then
        return nil
    end
    local members = {}
    local seen = {}
    for part in string.gmatch(csv, '[^,]+') do
        local clean = stripRealm(part)
        if not isValidCharName(clean) or seen[clean] then return nil end
        seen[clean] = true
        members[#members + 1] = clean
        if #members > MAX_ALTS then return nil end
    end
    if #members == 0 then return nil end
    if not seen[main] then
        if #members >= MAX_ALTS then return nil end
        table.insert(members, 1, main)
    end
    return main, epoch, seq, members
end

local function isVerifiedLocalSender(bucket, player)
    local own = bucket and bucket.own
    if not own or not isValidCharName(own.main) or not player then return false end
    if player == own.main then return true end
    local g = bucket.groups[own.main]
    return type(g) == 'table' and hasMember(g.members, player)
end

local function commitGroup(bucket, main, epoch, seq, members, allowEqualSameGroup)
    local groups = bucket.groups
    local owners = bucket.owners
    local existing = groups[main]
    if type(existing) == 'table' then
        local cmp = compareOrder(epoch, seq, main, existing.epoch, existing.seq, existing.main)
        if cmp < 0 or (not allowEqualSameGroup and cmp == 0) then
            return false
        end
    end
    local toRemove = {}
    for i = 1, #members do
        local ownerRec = owners[members[i]]
        if type(ownerRec) == 'table' and ownerRec.main and ownerRec.main ~= main then
            if compareOrder(epoch, seq, main, ownerRec.epoch, ownerRec.seq, ownerRec.main) <= 0 then
                return false
            end
            toRemove[ownerRec.main] = true
        end
    end
    for oldMain in pairs(toRemove) do
        groups[oldMain] = nil
        clearOwnersForGroup(owners, oldMain)
    end
    if groups[main] then
        clearOwnersForGroup(owners, main)
    elseif countMapEntries(groups) >= MAX_GROUPS then
        pruneOldestGroup(bucket)
    end
    groups[main] = {
        main = main,
        epoch = epoch,
        seq = seq,
        updatedAt = nowServerTime(),
        members = members,
    }
    setOwnersForGroup(owners, main, epoch, seq, members)
    return true
end

local function syncOwnIntoLocalCache(bucket)
    local own = bucket and bucket.own
    if not own or not isValidCharName(own.main) then return end
    local members = buildOwnMemberList(own)
    if #members == 0 then return end
    local epoch = math.max(1, tonumber(own.epoch) or 1)
    local seq = math.max(1, tonumber(own.seq) or 1)
    commitGroup(bucket, own.main, epoch, seq, members, true)
end

function Alts:RecordLocalCharacter()
    local bucket = ensureScopeBucket(true)
    if not bucket then return false end
    local player = currentPlayerName()
    if not isValidCharName(player) then return false end

    local own = bucket.own
    local level = type(UnitLevel) == 'function' and tonumber(UnitLevel('player')) or 0
    if not level or level < 1 or level > 60 then level = 0 end
    local classFile = nil
    if type(UnitClass) == 'function' then
        local _, cf = UnitClass('player')
        if type(cf) == 'string' and cf ~= '' then classFile = cf end
    end

    local prev = own.chars[player]
    local isNewChar = (type(prev) ~= 'table')
    local levelChanged = (not isNewChar and level > 0 and prev.level ~= level)
    own.chars[player] = {
        level = level > 0 and level or (prev and prev.level or 0),
        classFile = classFile or (prev and prev.classFile),
        seenAt = nowServerTime(),
    }

    local mainChanged = false
    local membersChanged = isNewChar
    local nextMain = own.main
    if not own.mainExplicit or not isValidCharName(own.main) or not own.chars[own.main] then
        local picked = pickAutoMain(own.chars, own.main)
        if picked and picked ~= own.main then
            nextMain = picked
            mainChanged = true
        elseif not isValidCharName(own.main) then
            nextMain = player
            mainChanged = true
        end
    end

    if mainChanged then
        local nextEpoch, nextSeq = nextOwnOrderForNewMain(bucket, own.chars)
        if not nextEpoch then
            mainChanged = false
        else
            local oldMain = own.main
            own.main = nextMain
            own.epoch, own.seq = nextEpoch, nextSeq
            if oldMain and bucket.groups[oldMain] then
                bucket.groups[oldMain] = nil
                clearOwnersForGroup(bucket.owners, oldMain)
            end
            syncOwnIntoLocalCache(bucket)
            if type(OldKraken.Fire) == 'function' then OldKraken:Fire('GUILD_ROSTER_ALTS_UPDATED') end
        end
    elseif membersChanged then
        if (tonumber(own.epoch) or 0) <= 0 then
            own.epoch = math.max(1, nowServerTime())
        end
        own.seq = (tonumber(own.seq) or 0) + 1
        syncOwnIntoLocalCache(bucket)
        if type(OldKraken.Fire) == 'function' then OldKraken:Fire('GUILD_ROSTER_ALTS_UPDATED') end
    elseif levelChanged or not bucket.groups[own.main] then
        if (tonumber(own.epoch) or 0) <= 0 then
            own.epoch = math.max(1, nowServerTime())
            own.seq = math.max(1, tonumber(own.seq) or 1)
        end
        syncOwnIntoLocalCache(bucket)
        if levelChanged and type(OldKraken.Fire) == 'function' then OldKraken:Fire('GUILD_ROSTER_ALTS_UPDATED') end
    end
    return mainChanged or membersChanged
end

function Alts:BroadcastOwnAlts(force)
    local comm = OldKraken.Communication
    if not comm or type(comm.SendProtocol) ~= 'function' then return false end
    if type(comm.queue) == 'table' and #comm.queue > 8 then
        return false
    end
    local bucket, scopeKey = ensureScopeBucket(false)
    if not bucket or not scopeKey then return false end
    local player = currentPlayerName()
    if not isVerifiedLocalSender(bucket, player) then return false end
    local own = bucket.own
    local members = buildOwnMemberList(own)
    if #members == 0 then return false end

    local epoch = math.max(1, tonumber(own.epoch) or 1)
    local seq = math.max(1, tonumber(own.seq) or 1)
    local now = type(GetTime) == 'function' and GetTime() or os.clock()
    local last = lastBroadcastByScope[scopeKey]
    if not force and last and last.epoch == epoch and last.seq == seq and (now - last.at) < BROADCAST_COOLDOWN then
        return false
    end

    local payload = serializeGroup(own.main, epoch, seq, members)
    local ok = comm:SendProtocol('GRALT', payload)
    if ok then
        lastBroadcastByScope[scopeKey] = { epoch = epoch, seq = seq, at = now }
    end
    return ok and true or false
end

function Alts:GetOwnCharacters()
    local bucket = ensureScopeBucket(false)
    if not bucket then return {}, nil, false end
    local own = bucket.own
    local list = {}
    for name, info in pairs(own.chars) do
        if isValidCharName(name) and type(info) == 'table' then
            list[#list + 1] = {
                name = name,
                level = tonumber(info.level) or 0,
                classFile = info.classFile,
                isMain = (name == own.main),
            }
        end
    end
    table.sort(list, function(a, b)
        if a.isMain ~= b.isMain then return a.isMain end
        if a.level ~= b.level then return a.level > b.level end
        return a.name < b.name
    end)
    return list, own.main, own.mainExplicit == true
end

function Alts:SetMain(charName)
    local clean = stripRealm(charName)
    if not isValidCharName(clean) then return false end
    local bucket = ensureScopeBucket(true)
    if not bucket then return false end
    local own = bucket.own
    if not own.chars[clean] then return false end

    local oldMain = own.main
    local changed = (oldMain ~= clean) or (own.mainExplicit ~= true)
    if changed then
        local nextEpoch, nextSeq = nextOwnOrderForNewMain(bucket, own.chars)
        if not nextEpoch then return false end
        own.main = clean
        own.mainExplicit = true
        own.epoch, own.seq = nextEpoch, nextSeq
        if oldMain and oldMain ~= clean then
            bucket.groups[oldMain] = nil
            clearOwnersForGroup(bucket.owners, oldMain)
        end
        syncOwnIntoLocalCache(bucket)
        if type(OldKraken.Fire) == 'function' then OldKraken:Fire('GUILD_ROSTER_ALTS_UPDATED') end
        self:BroadcastOwnAlts(true)
    end
    return true
end

function Alts:GetMemberGroup(memberName, rosterLookup)
    local target = stripRealm(memberName)
    if not isValidCharName(target) then return nil end
    local bucket = ensureScopeBucket(false)
    if not bucket then return nil end

    local own = bucket.own
    local sourceMain, sourceMembers
    if isValidCharName(own.main) and (target == own.main or own.chars[target]) then
        sourceMain = own.main
        sourceMembers = buildOwnMemberList(own)
    else
        local g = bucket.groups[target]
        if not g then
            local ownerRec = bucket.owners[target]
            if type(ownerRec) == 'table' and ownerRec.main then
                g = bucket.groups[ownerRec.main]
            end
        end
        if not g then
            for _, candidate in pairs(bucket.groups) do
                if type(candidate) == 'table' and hasMember(candidate.members, target) then
                    g = candidate
                    break
                end
            end
        end
        if not g then return nil end
        sourceMain = g.main
        sourceMembers = g.members
    end

    if type(sourceMembers) ~= 'table' or #sourceMembers < 2 or not hasMember(sourceMembers, target) then return nil end

    local filtered = {}
    for i = 1, #sourceMembers do
        local m = sourceMembers[i]
        if not rosterLookup or rosterLookup[m] then
            filtered[#filtered + 1] = m
        end
    end
    if #filtered < 2 then return nil end

    return {
        main = sourceMain,
        members = filtered,
    }
end

local function handleAltData(sender, _, payload)
    local main, epoch, seq, members = parseGroupPayload(payload)
    if not main then return end
    if epoch > (nowServerTime() + MAX_FUTURE_EPOCH_SKEW) then return end
    local senderShort = stripRealm(sender)
    if not isValidCharName(senderShort) then return end

    local bucket = ensureScopeBucket(true)
    if not bucket then return end
    local groups = bucket.groups
    local owners = bucket.owners

    local existing = groups[main]
    local isAuthoritative = (senderShort == main)
    local isVerifiedAlt = (type(existing) == 'table' and hasMember(existing.members, senderShort))
    if not isAuthoritative and not isVerifiedAlt then
        return
    end
    if type(existing) == 'table' and compareOrder(epoch, seq, main, existing.epoch, existing.seq, existing.main) <= 0 then
        return
    end

    for i = 1, #members do
        local ownerRec = owners[members[i]]
        if type(ownerRec) == 'table' and ownerRec.main and ownerRec.main ~= main then
            if compareOrder(epoch, seq, main, ownerRec.epoch, ownerRec.seq, ownerRec.main) <= 0 then
                return
            end
            if not isAuthoritative then
                return
            end
        end
    end

    if bucket.own and bucket.own.mainExplicit and bucket.own.chars then
        if bucket.own.chars[main] and main ~= bucket.own.main then
            return
        end
        for i = 1, #members do
            if bucket.own.chars[members[i]] and main ~= bucket.own.main then
                return
            end
        end
    end

    if not commitGroup(bucket, main, epoch, seq, members) then
        return
    end

    if bucket.own and not bucket.own.mainExplicit and bucket.own.chars and bucket.own.chars[main] then
        if compareOrder(epoch, seq, main, bucket.own.epoch or 0, bucket.own.seq or 0, bucket.own.main or '') > 0 then
            bucket.own.main = main
            bucket.own.epoch = epoch
            bucket.own.seq = seq
        end
    end

    if type(OldKraken.Fire) == 'function' then OldKraken:Fire('GUILD_ROSTER_ALTS_UPDATED') end
end

local function pruneQueryCache(now)
    local count = 0
    local oldestKey, oldestTime = nil, nil
    for k, ts in pairs(queryReplyBySender) do
        if (now - ts) >= QUERY_CACHE_TTL then
            queryReplyBySender[k] = nil
        else
            count = count + 1
            if not oldestTime or ts < oldestTime then
                oldestKey, oldestTime = k, ts
            end
        end
    end
    if count >= MAX_QUERY_CACHE and oldestKey then
        queryReplyBySender[oldestKey] = nil
    end
end

local function handleAltQuery(sender)
    local senderShort = stripRealm(sender)
    local player = currentPlayerName()
    if not isValidCharName(senderShort) or senderShort == player then return end

    local now = type(GetTime) == 'function' and GetTime() or os.clock()
    pruneQueryCache(now)
    local prevReply = queryReplyBySender[senderShort]
    if prevReply and (now - prevReply) < QUERY_REPLY_COOLDOWN then return end

    local bucket = ensureScopeBucket(false)
    if not bucket or not isVerifiedLocalSender(bucket, player) then return end
    local own = bucket.own
    local members = buildOwnMemberList(own)
    if #members == 0 then return end

    local comm = OldKraken.Communication
    if not comm or type(comm.SendProtocol) ~= 'function' then return end
    if type(comm.queue) == 'table' and #comm.queue > 16 then return end

    local payload = serializeGroup(own.main, math.max(1, tonumber(own.epoch) or 1), math.max(1, tonumber(own.seq) or 1), members)
    if comm:SendProtocol('GRALT', payload, sender) then
        queryReplyBySender[senderShort] = now
    end
end

if OldKraken.Communication and type(OldKraken.Communication.RegisterHandler) == 'function' then
    OldKraken.Communication:RegisterHandler('GRALT', handleAltData)
    OldKraken.Communication:RegisterHandler('GRALTQ', handleAltQuery)
end

local syncRetriesByScope = {}
local MAX_SYNC_RETRIES = 6
local retryPending = false

local function runInitialSync()
    retryPending = false
    if not OldKraken.DB then return end
    local changed = Alts:RecordLocalCharacter()
    local scopeKey = currentScopeKey()
    if not scopeKey then return end
    local comm = OldKraken.Communication
    local queueBusy = comm and type(comm.queue) == 'table' and #comm.queue > 8
    local sentBroadcast = Alts:BroadcastOwnAlts(changed)
    local needQuery = not queriedScopes[scopeKey]
    if needQuery and comm and type(comm.SendProtocol) == 'function' and not queueBusy then
        if comm:SendProtocol('GRALTQ', '') then
            queriedScopes[scopeKey] = true
            needQuery = false
        end
    end
    local needBroadcast = false
    if not sentBroadcast then
        local bucket = ensureScopeBucket(false)
        local own = bucket and bucket.own
        if type(own) == 'table' and isValidCharName(own.main) then
            local last = lastBroadcastByScope[scopeKey]
            local ownEpoch = math.max(1, tonumber(own.epoch) or 1)
            local ownSeq = math.max(1, tonumber(own.seq) or 1)
            needBroadcast = (not last or last.epoch ~= ownEpoch or last.seq ~= ownSeq)
        end
    end
    if needBroadcast or needQuery then
        local retries = syncRetriesByScope[scopeKey] or 0
        if retries < MAX_SYNC_RETRIES and not retryPending then
            if type(C_Timer) == 'table' and type(C_Timer.After) == 'function' then
                syncRetriesByScope[scopeKey] = retries + 1
                retryPending = true
                C_Timer.After(4, runInitialSync)
            end
        end
    else
        syncRetriesByScope[scopeKey] = 0
    end
end

function Alts:Connect()
    if not OldKraken.DB then return false end
    if connected then
        self:RecordLocalCharacter()
        return true
    end
    connected = true
    if type(C_Timer) == 'table' and type(C_Timer.After) == 'function' then
        C_Timer.After(2, runInitialSync)
    else
        runInitialSync()
    end
    return true
end

if type(CreateFrame) == 'function' then
    local eventFrame = CreateFrame('Frame')
    if eventFrame and type(eventFrame.RegisterEvent) == 'function' and type(eventFrame.SetScript) == 'function' then
        eventFrame:RegisterEvent('PLAYER_ENTERING_WORLD')
        eventFrame:RegisterEvent('GUILD_ROSTER_UPDATE')
        eventFrame:SetScript('OnEvent', function()
            local t0 = OldKraken and OldKraken.perfEnabled and type(debugprofilestop) == 'function' and debugprofilestop() or nil
            if connected and OldKraken.DB then
                runInitialSync()
            end
            if t0 and OldKraken.PerfRecord then OldKraken:PerfRecord('alts.event', debugprofilestop() - t0) end
        end)
    end
end

if type(OldKraken.On) == 'function' then
    OldKraken:On('INITIALIZED', function()
        Alts:Connect()
    end)
end