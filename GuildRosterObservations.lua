-- GuildRosterObservations.lua — local-only guild roster presence and daily aggregate storage.
-- Stores client-observed presence timestamps and nameless daily aggregates scoped by realm and guild.

local OldKraken = _G.OldKraken
if not OldKraken then return end

local Observations = {}
OldKraken.GuildRosterObservations = Observations

local OBSERVATION_SCHEMA_VERSION = 2

-- Conservative bounded retention limits per guild/realm scope:
-- * MAX_PRESENCE_ENTRIES = 1500: safely above the 1000-member WoW guild cap while bounding long-term turnover growth.
-- * MAX_DAILY_ENTRIES = 365: retains up to one year of daily roster snapshots per scope.
-- * PRESENCE_RETENTION_SECONDS = 365 days: prunes stale character presence not locally observed for over a year.
local MAX_PRESENCE_ENTRIES = 1500
local MAX_DAILY_ENTRIES = 365
local PRESENCE_RETENTION_SECONDS = 365 * 86400

local function isSecret(value)
    return type(issecretvalue) == "function" and issecretvalue(value)
end

local function isValidText(value, maxLen)
    if isSecret(value) or type(value) ~= "string" or value == "" then
        return false
    end
    if maxLen and #value > maxLen then
        return false
    end
    return not string.find(value, "[%z\1-\31\127]")
end

local function stripRealm(name)
    if not isValidText(name, 96) then return nil end
    local dash = string.find(name, "-", 1, true)
    if dash then
        name = string.sub(name, 1, dash - 1)
    end
    if name == "" or #name > 48 or string.find(name, "[%^%,%|%c]") then
        return nil
    end
    return name
end

local function isPositiveInteger(value)
    return not isSecret(value) and type(value) == "number" and value > 0 and math.floor(value) == value
end

local function isNonNegativeInteger(value)
    return not isSecret(value) and type(value) == "number" and value >= 0 and math.floor(value) == value
end

local function getNow(overrideNow)
    if overrideNow ~= nil then
        if isPositiveInteger(overrideNow) then
            return overrideNow
        end
        return nil
    end
    if type(GetServerTime) == "function" then
        local t = GetServerTime()
        if type(t) == "number" and t > 0 then
            return math.floor(t)
        end
    end
    if type(time) == "function" then
        local t = time()
        if type(t) == "number" and t > 0 then
            return math.floor(t)
        end
    end
    return nil
end

local function formatUtcDay(ts)
    if type(date) == "function" then
        return date("!%Y-%m-%d", ts)
    end
    if type(os) == "table" and type(os.date) == "function" then
        return os.date("!%Y-%m-%d", ts)
    end
    return "day-" .. tostring(math.floor(ts / 86400))
end

local function currentGuildName()
    if type(IsInGuild) == "function" and not IsInGuild() then
        return nil
    end
    if type(GetGuildInfo) ~= "function" then
        return nil
    end
    local guild = GetGuildInfo("player")
    if not isValidText(guild, 128) then
        return nil
    end
    return guild
end

--- Returns the current realm+guild scope key, or nil if the player is not in a valid guild scope.
function Observations:GetScopeKey()
    local guild = currentGuildName()
    if not guild then return nil end

    local realm = nil
    if OldKraken.Database and type(OldKraken.Database.GetRealmScope) == "function" then
        realm = OldKraken.Database:GetRealmScope()
    elseif type(GetRealmName) == "function" then
        local r = GetRealmName()
        if isValidText(r, 128) then realm = r end
    end

    if not isValidText(realm, 128) then
        return nil
    end
    return realm .. "\001" .. guild
end

--- Returns the documented retention and schema limits for this module.
function Observations:GetLimits()
    return {
        schemaVersion = OBSERVATION_SCHEMA_VERSION,
        maxPresenceEntries = MAX_PRESENCE_ENTRIES,
        maxDailyEntries = MAX_DAILY_ENTRIES,
        maxOnlineSamplesPerDay = MAX_ONLINE_SAMPLES_PER_DAY,
        presenceRetentionSeconds = PRESENCE_RETENTION_SECONDS,
    }
end


local COLLECTION_INTERVAL_SECONDS = 6 * 60 * 60
local RETRY_INTERVAL_SECONDS = 10 * 60
local EXHAUSTED_PAUSE_SECONDS = 6 * 60 * 60
local MAX_ONLINE_SAMPLES_PER_DAY = 4

local function normalizeOnlineSamples(entry)
    if type(entry) ~= "table" then return {} end
    if type(entry.onlineSamples) ~= "table" then
        entry.onlineSamples = {}
        if isPositiveInteger(entry.recordedAt)
            and isNonNegativeInteger(entry.online)
            and isPositiveInteger(entry.total) then
            entry.onlineSamples[1] = {
                ts = entry.recordedAt,
                online = entry.online,
                total = entry.total,
            }
        end
        return entry.onlineSamples
    end

    local clean = {}
    local seen = {}
    for i = 1, #entry.onlineSamples do
        local sample = entry.onlineSamples[i]
        if type(sample) == "table"
            and isPositiveInteger(sample.ts)
            and isNonNegativeInteger(sample.online)
            and isPositiveInteger(sample.total)
            and sample.online <= sample.total
            and not seen[sample.ts]
            and #clean < MAX_ONLINE_SAMPLES_PER_DAY then
            seen[sample.ts] = true
            clean[#clean + 1] = {
                ts = sample.ts,
                online = sample.online,
                total = sample.total,
            }
        end
    end
    entry.onlineSamples = clean
    return clean
end

local function migrateObservationBucket(bucket, now)
    local version = isPositiveInteger(bucket.schemaVersion) and bucket.schemaVersion or 1
    if version < 2 then
        local latest = nil
        for _, presence in pairs(bucket.presence) do
            if type(presence) == "table" and isPositiveInteger(presence.lastSeenAt) then
                latest = math.max(latest or 0, presence.lastSeenAt)
            end
        end
        for _, daily in pairs(bucket.daily) do
            if type(daily) == "table" then
                normalizeOnlineSamples(daily)
                if isPositiveInteger(daily.recordedAt) then
                    latest = math.max(latest or 0, daily.recordedAt)
                end
            end
        end
        if not isPositiveInteger(bucket.lastCollectAt) and latest then
            bucket.lastCollectAt = latest
        end
        if not isPositiveInteger(bucket.retryCount) then
            bucket.retryCount = 0
        end
        if not isPositiveInteger(bucket.nextAttemptAt) then
            bucket.nextAttemptAt = isPositiveInteger(bucket.lastCollectAt)
                and (bucket.lastCollectAt + COLLECTION_INTERVAL_SECONDS)
                or (now or getNow() or 0)
        end
        bucket.schemaVersion = 2
    else
        for _, daily in pairs(bucket.daily) do
            if type(daily) == "table" then normalizeOnlineSamples(daily) end
        end
    end
end

local function getCollectionState(bucket, now)
    now = now or getNow() or 0
    local last = bucket.lastCollectAt
    if not isPositiveInteger(last) or last > now + 86400 then
        last = nil
        bucket.lastCollectAt = nil
    end

    local count = bucket.retryCount
    local invalidCount = not isNonNegativeInteger(count) or count > 3
    if invalidCount then
        count = 0
        bucket.retryCount = 0
    end

    local nextAt = bucket.nextAttemptAt
    if not isPositiveInteger(nextAt) or nextAt > now + (30 * 86400) then
        if invalidCount then
            nextAt = now + EXHAUSTED_PAUSE_SECONDS
        elseif count >= 3 then
            nextAt = now + EXHAUSTED_PAUSE_SECONDS
        elseif count > 0 then
            nextAt = now + RETRY_INTERVAL_SECONDS
        elseif last then
            nextAt = last + COLLECTION_INTERVAL_SECONDS
        else
            nextAt = now
        end
        bucket.nextAttemptAt = nextAt
    end

    if invalidCount then
        nextAt = math.max(nextAt, now + EXHAUSTED_PAUSE_SECONDS)
    end
    if last then
        nextAt = math.max(nextAt, last + COLLECTION_INTERVAL_SECONDS)
    end
    bucket.nextAttemptAt = nextAt

    return {
        lastCollectAt = last,
        nextAttemptAt = nextAt,
        retryCount = count,
    }
end

local function nextUtcMidnight(now)
    return (math.floor(now / 86400) + 1) * 86400
end

local function ensureScopeBucket(createIfMissing, now)
    local db = OldKraken.DB
    if type(db) ~= "table" then
        return nil, nil
    end
    local scopeKey = Observations:GetScopeKey()
    if not scopeKey then
        return nil, nil
    end

    if type(db.roster) ~= "table" then
        if not createIfMissing then return nil, scopeKey end
        db.roster = {}
    end
    if type(db.roster.observations) ~= "table" then
        if not createIfMissing then return nil, scopeKey end
        db.roster.observations = {}
    end

    local bucket = db.roster.observations[scopeKey]
    if type(bucket) ~= "table" then
        if not createIfMissing then return nil, scopeKey end
        bucket = {
            schemaVersion = OBSERVATION_SCHEMA_VERSION,
            startedAt = now or getNow() or 0,
            presence = {},
            daily = {},
            retryCount = 0,
            nextAttemptAt = now or getNow() or 0,
        }
        db.roster.observations[scopeKey] = bucket
    else
        if type(bucket.presence) ~= "table" then bucket.presence = {} end
        if type(bucket.daily) ~= "table" then bucket.daily = {} end
        if not isPositiveInteger(bucket.startedAt) then
            bucket.startedAt = now or getNow() or 0
        end
        migrateObservationBucket(bucket, now or getNow())
    end

    return bucket, scopeKey
end

--- Returns the observation bucket for the current realm+guild scope, or nil.
function Observations:GetBucket(createIfMissing)
    local bucket = ensureScopeBucket(createIfMissing == true, nil)
    return bucket
end

local function prunePresence(presence, now)
    if type(presence) ~= "table" then return 0 end

    local keys = {}
    local pruned = 0
    for k, entry in pairs(presence) do
        if type(k) ~= "string" or type(entry) ~= "table" then
            presence[k] = nil
            pruned = pruned + 1
        else
            local lastSeen = entry.lastSeenAt
            if now and now > PRESENCE_RETENTION_SECONDS and isPositiveInteger(lastSeen) and (now - lastSeen) > PRESENCE_RETENTION_SECONDS then
                presence[k] = nil
                pruned = pruned + 1
            else
                keys[#keys + 1] = k
            end
        end
    end

    if #keys > MAX_PRESENCE_ENTRIES then
        table.sort(keys, function(a, b)
            local ea = presence[a]
            local eb = presence[b]
            local ta = (type(ea) == "table" and isPositiveInteger(ea.lastSeenAt)) and ea.lastSeenAt or -1
            local tb = (type(eb) == "table" and isPositiveInteger(eb.lastSeenAt)) and eb.lastSeenAt or -1
            if ta ~= tb then
                return ta < tb
            end
            return a < b
        end)
        local excess = #keys - MAX_PRESENCE_ENTRIES
        for i = 1, excess do
            presence[keys[i]] = nil
            pruned = pruned + 1
        end
    end

    return pruned
end

local function pruneDaily(daily)
    if type(daily) ~= "table" then return 0 end

    local keys = {}
    local pruned = 0
    for k, entry in pairs(daily) do
        if type(k) ~= "string" or type(entry) ~= "table" then
            daily[k] = nil
            pruned = pruned + 1
        else
            keys[#keys + 1] = k
        end
    end

    if #keys > MAX_DAILY_ENTRIES then
        table.sort(keys, function(a, b)
            local ea = daily[a]
            local eb = daily[b]
            local ta = (type(ea) == "table" and isPositiveInteger(ea.recordedAt)) and ea.recordedAt or 0
            local tb = (type(eb) == "table" and isPositiveInteger(eb.recordedAt)) and eb.recordedAt or 0
            if ta ~= tb then
                return ta < tb
            end
            return a < b
        end)
        local excess = #keys - MAX_DAILY_ENTRIES
        for i = 1, excess do
            daily[keys[i]] = nil
            pruned = pruned + 1
        end
    end

    return pruned
end

--- Applies bounded retention to the current scope bucket.
function Observations:Prune(overrideNow)
    local bucket = ensureScopeBucket(false, nil)
    if not bucket then return 0, 0 end
    local now = getNow(overrideNow)
    local p = prunePresence(bucket.presence, now)
    local d = pruneDaily(bucket.daily)
    return p, d
end

local function normalizeSnapshotInput(snapshot, options)
    if type(snapshot) ~= "table" then
        return nil, "invalid_snapshot"
    end

    local opts = type(options) == "table" and options or {}
    local members
    local isComplete
    local expectedTotal

    if type(snapshot.members) == "table" then
        members = snapshot.members
        isComplete = snapshot.isComplete == true or snapshot.complete == true or opts.isComplete == true or opts.complete == true
        expectedTotal = snapshot.expectedTotal or snapshot.total or opts.expectedTotal or opts.total
    else
        members = snapshot
        isComplete = opts.isComplete == true or opts.complete == true
        expectedTotal = opts.expectedTotal or opts.total
    end

    if not isComplete then
        return nil, "incomplete_snapshot"
    end

    if type(members) ~= "table" or #members == 0 then
        return nil, "empty_or_invalid_snapshot"
    end

    if expectedTotal ~= nil then
        if not isPositiveInteger(expectedTotal) or #members ~= expectedTotal then
            return nil, "incomplete_snapshot"
        end
    end

    local normalized = {}
    local seen = {}
    for i = 1, #members do
        local m = members[i]
        if type(m) ~= "table" then
            return nil, "incomplete_snapshot"
        end
        local charName = stripRealm(m.name)
        if not charName then
            return nil, "incomplete_snapshot"
        end
        if seen[charName] then
            return nil, "duplicate_member"
        end
        seen[charName] = true
        normalized[#normalized + 1] = {
            charName = charName,
            isOnline = m.isOnline == true,
            classKey = isValidText(m.classFile, 32) and m.classFile or (isValidText(m.class, 32) and m.class or nil),
            raceKey = isValidText(m.raceFile, 32) and m.raceFile or (isValidText(m.race, 32) and m.race or nil),
            level = isPositiveInteger(m.level) and m.level or nil,
            rankKey = isNonNegativeInteger(m.rankIndex) and m.rankIndex or (isValidText(m.rank, 64) and m.rank or nil),
            zone = (m.isOnline == true and isValidText(m.zone, 96)) and m.zone or nil,
        }
    end

    if #normalized == 0 then
        return nil, "empty_or_invalid_snapshot"
    end

    return normalized, seen
end

local function incrementCount(tbl, key)
    tbl[key] = (tbl[key] or 0) + 1
end

--- Pure aggregator over a normalized or validated complete member list.
--- Produces nameless aggregate distributions using only reliable fields.
function Observations:BuildDailyAggregate(members, timestamp, rosterLookup)
    if type(members) ~= "table" or #members == 0 then
        return nil
    end

    local total = 0
    local online = 0
    local classes, hasClasses = {}, false
    local races, hasRaces = {}, false
    local levels, hasLevels = {}, false
    local ranks, hasRanks = {}, false
    local onlineZones, hasOnlineZones = {}, false

    local altsModule = OldKraken.GuildRosterAlts
    local hasAltsSource = type(altsModule) == "table" and type(altsModule.GetMemberGroup) == "function"
    local linkedMembers = 0
    local mains = 0
    local alts = 0
    local unlinked = 0
    local linkedGroups = 0
    local seenGroups = {}

    local lookup = rosterLookup
    if hasAltsSource and type(lookup) ~= "table" then
        lookup = {}
        for i = 1, #members do
            local m = members[i]
            local cn = type(m) == "table" and (m.charName or stripRealm(m.name)) or nil
            if cn then lookup[cn] = true end
        end
    end

    for i = 1, #members do
        local m = members[i]
        if type(m) == "table" then
            local charName = m.charName or stripRealm(m.name)
            if charName then
                total = total + 1
                local isOnline = m.isOnline == true
                if isOnline then
                    online = online + 1
                end

                local classKey = m.classKey or (isValidText(m.classFile, 32) and m.classFile or (isValidText(m.class, 32) and m.class or nil))
                if classKey then
                    incrementCount(classes, classKey)
                    hasClasses = true
                end

                local raceKey = m.raceKey or (isValidText(m.raceFile, 32) and m.raceFile or (isValidText(m.race, 32) and m.race or nil))
                if raceKey then
                    incrementCount(races, raceKey)
                    hasRaces = true
                end

                local level = isPositiveInteger(m.level) and m.level or nil
                if level then
                    incrementCount(levels, level)
                    hasLevels = true
                end

                local rankKey = m.rankKey
                if rankKey == nil then
                    rankKey = isNonNegativeInteger(m.rankIndex) and m.rankIndex or (isValidText(m.rank, 64) and m.rank or nil)
                end
                if rankKey ~= nil then
                    incrementCount(ranks, rankKey)
                    hasRanks = true
                end

                local zone = m.zone
                if zone == nil and isOnline and isValidText(m.zone, 96) then
                    zone = m.zone
                end
                if isOnline and isValidText(zone, 96) then
                    incrementCount(onlineZones, zone)
                    hasOnlineZones = true
                end

                if hasAltsSource then
                    local group = altsModule:GetMemberGroup(charName, lookup)
                    if type(group) == "table" and isValidText(group.main, 48) and type(group.members) == "table" and #group.members >= 2 then
                        linkedMembers = linkedMembers + 1
                        if charName == group.main then
                            mains = mains + 1
                        else
                            alts = alts + 1
                        end
                        if not seenGroups[group.main] then
                            seenGroups[group.main] = true
                            linkedGroups = linkedGroups + 1
                        end
                    else
                        unlinked = unlinked + 1
                    end
                end
            end
        end
    end

    if total == 0 then
        return nil
    end

    local aggregate = {
        date = formatUtcDay(timestamp),
        recordedAt = timestamp,
        total = total,
        online = online,
    }

    if hasClasses then aggregate.classes = classes end
    if hasRaces then aggregate.races = races end
    if hasLevels then aggregate.levels = levels end
    if hasRanks then aggregate.ranks = ranks end
    if hasOnlineZones then aggregate.onlineZones = onlineZones end
    if hasAltsSource then
        aggregate.mainAlt = {
            linkedMembers = linkedMembers,
            mains = mains,
            alts = alts,
            unlinked = unlinked,
            linkedGroups = linkedGroups,
        }
    end

    return aggregate
end

--- Records a complete guild roster snapshot into local SavedVariables.
--- Updates local per-character presence, one static daily aggregate, and up to four timestamped online samples.
function Observations:RecordSnapshot(snapshot, options)
    local opts = type(options) == "table" and options or {}
    local now = getNow(opts.now)
    if not now then return false, "invalid_timestamp" end

    local normalized, seenOrReason = normalizeSnapshotInput(snapshot, opts)
    if not normalized then return false, seenOrReason end

    local bucket, scopeKey = ensureScopeBucket(true, now)
    if not bucket then return false, scopeKey and "db_unavailable" or "no_guild_scope" end

    local presence = bucket.presence
    for i = 1, #normalized do
        local charName = normalized[i].charName
        local existing = presence[charName]
        if type(existing) ~= "table" then
            presence[charName] = { firstSeenAt = now, lastSeenAt = now }
        else
            local firstSeen = isPositiveInteger(existing.firstSeenAt) and existing.firstSeenAt or now
            local lastSeen = isPositiveInteger(existing.lastSeenAt) and existing.lastSeenAt or now
            existing.firstSeenAt = math.min(firstSeen, now)
            existing.lastSeenAt = math.max(lastSeen, now)
        end
    end

    local dayKey = formatUtcDay(now)
    local daily = bucket.daily[dayKey]
    local dailyCreated = false
    if type(daily) ~= "table" or daily.date ~= dayKey then
        daily = self:BuildDailyAggregate(normalized, now, seenOrReason)
        if daily then
            daily.onlineSamples = {}
            bucket.daily[dayKey] = daily
            dailyCreated = true
        end
    end

    if type(daily) == "table" then
        local samples = normalizeOnlineSamples(daily)
        local duplicate = false
        for i = 1, #samples do
            if samples[i].ts == now then duplicate = true break end
        end
        if not duplicate and #samples < MAX_ONLINE_SAMPLES_PER_DAY then
            local online = 0
            for i = 1, #normalized do
                if normalized[i].isOnline then online = online + 1 end
            end
            samples[#samples + 1] = {
                ts = now,
                online = online,
                total = #normalized,
            }
        end
    end

    if opts.collectionSuccess == true then
        bucket.lastCollectAt = now
        bucket.retryCount = 0
        bucket.nextAttemptAt = now + COLLECTION_INTERVAL_SECONDS
    end

    prunePresence(bucket.presence, now)
    pruneDaily(bucket.daily)

    return true, {
        scopeKey = scopeKey,
        dayKey = dayKey,
        memberCount = #normalized,
        dailyCreated = dailyCreated,
    }
end

--- Records a roster already read by the caller, but only when its count is complete.
function Observations:RecordRoster(members, expectedTotal, options)
    if type(members) ~= "table" or type(expectedTotal) ~= "number" or expectedTotal <= 0 then
        return false, "incomplete_snapshot"
    end
    return self:RecordSnapshot({
        isComplete = true,
        expectedTotal = expectedTotal,
        members = members,
    }, options)
end

function Observations:GetCollectionState()
    local now = getNow()
    local bucket = ensureScopeBucket(false, now)
    if not bucket then return nil end
    local state = getCollectionState(bucket, now)
    return {
        lastCollectAt = state.lastCollectAt,
        nextAttemptAt = state.nextAttemptAt,
        retryCount = state.retryCount,
    }
end

-- One scheduled local collection per guild scope. Timers are one-shot and chunked;
-- roster UI loads are deliberately not a collection trigger.
local collectorFrame = CreateFrame("Frame")
local timerEpoch = 0
local collectGeneration = 0
local collecting = false
local collectingScope = nil
local scopeWaitAttempts = 0
local COLLECTION_TIMEOUT_SECONDS = 60
local MAX_TIMER_CHUNK_SECONDS = 900
local MAX_SCOPE_WAIT_ATTEMPTS = 3
local SCOPE_WAIT_SECONDS = 30

local function cancelCollection()
    collectGeneration = collectGeneration + 1
    collecting = false
    collectingScope = nil
end

local function armDelay(targetAt, epoch, callback)
    if type(C_Timer) ~= "table" or type(C_Timer.After) ~= "function" then return end
    local function step()
        if epoch ~= timerEpoch then return end
        if not IsInGuild or not IsInGuild() then return end
        local now = getNow()
        if not now then return end
        local remaining = targetAt - now
        if remaining > 0 then
            C_Timer.After(math.min(remaining, MAX_TIMER_CHUNK_SECONDS), step)
        else
            callback(epoch)
        end
    end
    local now = getNow()
    if not now then return end
    C_Timer.After(math.min(math.max(0, targetAt - now), MAX_TIMER_CHUNK_SECONDS), step)
end

local function armScheduler(resetScopeWait)
    timerEpoch = timerEpoch + 1
    local epoch = timerEpoch
    if resetScopeWait then scopeWaitAttempts = 0 end
    if not IsInGuild or not IsInGuild() then
        cancelCollection()
        return
    end

    local scope = Observations:GetScopeKey()
    if not scope then
        if scopeWaitAttempts < MAX_SCOPE_WAIT_ATTEMPTS then
            scopeWaitAttempts = scopeWaitAttempts + 1
            local now = getNow()
            if now then
                armDelay(now + SCOPE_WAIT_SECONDS, epoch, function()
                    if epoch ~= timerEpoch then return end
                    armScheduler(false)
                end)
            end
        end
        return
    end
    scopeWaitAttempts = 0

    local now = getNow()
    local bucket = ensureScopeBucket(true, now)
    if not bucket or not now then return end
    local state = getCollectionState(bucket, now)
    local dueAt = state.nextAttemptAt
    if state.lastCollectAt then
        dueAt = math.max(dueAt, state.lastCollectAt + COLLECTION_INTERVAL_SECONDS)
    end

    local dayKey = formatUtcDay(now)
    local daily = bucket.daily[dayKey]
    local samples = type(daily) == "table" and normalizeOnlineSamples(daily) or {}
    if #samples >= MAX_ONLINE_SAMPLES_PER_DAY then
        dueAt = math.max(nextUtcMidnight(now), state.lastCollectAt and (state.lastCollectAt + COLLECTION_INTERVAL_SECONDS) or now)
        bucket.nextAttemptAt = dueAt
    end

    armDelay(dueAt, epoch, function(timerToken)
        if timerToken ~= timerEpoch then return end
        if not IsInGuild or not IsInGuild() then return end
        if Observations:GetScopeKey() ~= scope then
            armScheduler(true)
            return
        end

        local attemptNow = getNow()
        if not attemptNow then return end
        local currentBucket = ensureScopeBucket(true, attemptNow)
        if not currentBucket then return end
        local currentState = getCollectionState(currentBucket, attemptNow)
        local effectiveDue = currentState.nextAttemptAt
        if currentState.lastCollectAt then
            effectiveDue = math.max(effectiveDue, currentState.lastCollectAt + COLLECTION_INTERVAL_SECONDS)
        end
        if attemptNow < effectiveDue then
            armScheduler(false)
            return
        end

        local currentDay = currentBucket.daily[formatUtcDay(attemptNow)]
        local currentSamples = type(currentDay) == "table" and normalizeOnlineSamples(currentDay) or {}
        if #currentSamples >= MAX_ONLINE_SAMPLES_PER_DAY then
            currentBucket.nextAttemptAt = math.max(
                nextUtcMidnight(attemptNow),
                currentState.lastCollectAt and (currentState.lastCollectAt + COLLECTION_INTERVAL_SECONDS) or attemptNow
            )
            armScheduler(false)
            return
        end

        if collecting then return end
        local retryCount = currentState.retryCount
        if retryCount >= 3 then retryCount = 0 end
        retryCount = retryCount + 1
        currentBucket.retryCount = retryCount
        currentBucket.nextAttemptAt = attemptNow + (retryCount >= 3 and EXHAUSTED_PAUSE_SECONDS or RETRY_INTERVAL_SECONDS)

        collectGeneration = collectGeneration + 1
        local generation = collectGeneration
        collecting = true
        collectingScope = scope

        local function failCollection()
            if generation ~= collectGeneration then return end
            if Observations:GetScopeKey() ~= scope then
                cancelCollection()
                armScheduler(true)
                return
            end
            collecting = false
            collectingScope = nil
            local failedAt = getNow() or attemptNow
            local failedBucket = ensureScopeBucket(true, failedAt)
            if failedBucket then
                local failedCount = isNonNegativeInteger(failedBucket.retryCount) and failedBucket.retryCount or 0
                if failedCount >= 3 then
                    failedBucket.retryCount = 0
                    failedBucket.nextAttemptAt = failedAt + EXHAUSTED_PAUSE_SECONDS
                else
                    failedBucket.retryCount = failedCount
                    failedBucket.nextAttemptAt = failedAt + RETRY_INTERVAL_SECONDS
                end
            end
            armScheduler(false)
        end

        if type(C_Timer) == "table" and type(C_Timer.After) == "function" then
            C_Timer.After(COLLECTION_TIMEOUT_SECONDS, function()
                if generation ~= collectGeneration then return end
                if not collecting or collectingScope ~= scope then return end
                failCollection()
            end)
        end

        local requested = false
        if C_GuildInfo and type(C_GuildInfo.GuildRoster) == "function" then
            requested = pcall(C_GuildInfo.GuildRoster)
        elseif type(GuildRoster) == "function" then
            requested = pcall(GuildRoster)
        end
        if not requested then failCollection() end
    end)
end

local function readCollectorSnapshot()
    if type(GetNumGuildMembers) ~= "function" or type(GetGuildRosterInfo) ~= "function" then
        return nil
    end
    local rawTotal = GetNumGuildMembers()
    local total = tonumber(rawTotal) or 0
    if total <= 0 then return nil end
    local members = {}
    for index = 1, total do
        local name, rankName, rankIndex, level, className, zone, _, _, isOnline, _, classFile = GetGuildRosterInfo(index)
        if type(name) ~= "string" or name == "" then return nil end
        members[#members + 1] = {
            name = name,
            rank = rankName,
            rankIndex = tonumber(rankIndex),
            level = tonumber(level) or 0,
            class = className,
            classFile = classFile,
            zone = zone,
            isOnline = isOnline == true,
        }
    end
    if #members ~= total then return nil end
    return members, total
end

local function onCollectorRosterUpdate()
    if not collecting then return end
    if not IsInGuild or not IsInGuild() then
        cancelCollection()
        armScheduler(true)
        return
    end
    local scope = Observations:GetScopeKey()
    if not scope then return end
    if scope ~= collectingScope then
        cancelCollection()
        armScheduler(true)
        return
    end

    local members, total = readCollectorSnapshot()
    if not members then return end

    local ok = Observations:RecordSnapshot({
        isComplete = true,
        expectedTotal = total,
        members = members,
    }, { collectionSuccess = true })
    if not ok then
        local bucket = ensureScopeBucket(true, getNow())
        if bucket then
            local now = getNow() or 0
            local count = isNonNegativeInteger(bucket.retryCount) and bucket.retryCount or 0
            if count >= 3 then
                bucket.retryCount = 0
                bucket.nextAttemptAt = now + EXHAUSTED_PAUSE_SECONDS
            else
                bucket.retryCount = count
                bucket.nextAttemptAt = now + RETRY_INTERVAL_SECONDS
            end
        end
    end

    cancelCollection()
    armScheduler(false)
end

collectorFrame:RegisterEvent("PLAYER_LOGIN")
collectorFrame:RegisterEvent("PLAYER_ENTERING_WORLD")
collectorFrame:RegisterEvent("PLAYER_GUILD_UPDATE")
collectorFrame:RegisterEvent("GUILD_ROSTER_UPDATE")
collectorFrame:SetScript("OnEvent", function(_, event)
    if event == "GUILD_ROSTER_UPDATE" then
        onCollectorRosterUpdate()
        return
    end

    if event == "PLAYER_GUILD_UPDATE" then
        local scope = Observations:GetScopeKey()
        if collecting and (not scope or scope ~= collectingScope) then
            cancelCollection()
        end
        armScheduler(true)
    elseif event == "PLAYER_LOGIN" or event == "PLAYER_ENTERING_WORLD" then
        armScheduler(true)
    end
end)

--- Returns the locally observed presence record { firstSeenAt, lastSeenAt } for a character, or nil.
function Observations:GetPresence(charName)
    local key = stripRealm(charName)
    if not key then return nil end
    local bucket = ensureScopeBucket(false, nil)
    if not bucket then return nil end
    local entry = bucket.presence[key]
    if type(entry) ~= "table" then return nil end
    if not isPositiveInteger(entry.firstSeenAt) or not isPositiveInteger(entry.lastSeenAt) then
        return nil
    end
    return {
        firstSeenAt = entry.firstSeenAt,
        lastSeenAt = entry.lastSeenAt,
    }
end

--- Returns the daily aggregate for the given UTC calendar day ("YYYY-MM-DD"), or nil.
function Observations:GetDailyAggregate(dayKey)
    if not isValidText(dayKey, 32) then return nil end
    local bucket = ensureScopeBucket(false, nil)
    if not bucket then return nil end
    local entry = bucket.daily[dayKey]
    if type(entry) ~= "table" then return nil end
    return entry
end

--- Returns observation metadata { schemaVersion, startedAt } for the current scope, or nil.
function Observations:GetMetadata()
    local bucket = ensureScopeBucket(false, nil)
    if not bucket then return nil end
    return {
        schemaVersion = bucket.schemaVersion,
        startedAt = bucket.startedAt,
    }
end
