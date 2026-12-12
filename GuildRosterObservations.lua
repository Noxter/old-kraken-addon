-- GuildRosterObservations.lua — local-only guild roster presence and daily aggregate storage.
-- Stores client-observed presence timestamps and nameless daily aggregates scoped by realm and guild.

local OldKraken = _G.OldKraken
if not OldKraken then return end

local Observations = {}
OldKraken.GuildRosterObservations = Observations

local OBSERVATION_SCHEMA_VERSION = 1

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
        presenceRetentionSeconds = PRESENCE_RETENTION_SECONDS,
    }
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
        }
        db.roster.observations[scopeKey] = bucket
    else
        -- Repair malformed sub-fields defensively without wiping valid data.
        if not isPositiveInteger(bucket.schemaVersion) then
            bucket.schemaVersion = OBSERVATION_SCHEMA_VERSION
        end
        if not isPositiveInteger(bucket.startedAt) then
            bucket.startedAt = now or getNow() or 0
        end
        if type(bucket.presence) ~= "table" then
            bucket.presence = {}
        end
        if type(bucket.daily) ~= "table" then
            bucket.daily = {}
        end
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
--- Updates per-character local observation timestamps (firstSeenAt, lastSeenAt)
--- and creates at most one nameless daily aggregate per UTC calendar day per scope.
function Observations:RecordSnapshot(snapshot, options)
    local opts = type(options) == "table" and options or {}
    local now = getNow(opts.now)
    if not now then
        return false, "invalid_timestamp"
    end

    local normalized, seenOrReason = normalizeSnapshotInput(snapshot, opts)
    if not normalized then
        return false, seenOrReason
    end

    local bucket, scopeKey = ensureScopeBucket(true, now)
    if not bucket then
        return false, scopeKey and "db_unavailable" or "no_guild_scope"
    end

    local presence = bucket.presence
    for i = 1, #normalized do
        local charName = normalized[i].charName
        local existing = presence[charName]
        if type(existing) ~= "table" then
            presence[charName] = {
                firstSeenAt = now,
                lastSeenAt = now,
            }
        else
            local firstSeen = isPositiveInteger(existing.firstSeenAt) and existing.firstSeenAt or now
            local lastSeen = isPositiveInteger(existing.lastSeenAt) and existing.lastSeenAt or now
            if now < firstSeen then
                firstSeen = now
            end
            if now > lastSeen then
                lastSeen = now
            end
            existing.firstSeenAt = firstSeen
            existing.lastSeenAt = lastSeen
        end
    end

    local dayKey = formatUtcDay(now)
    local dailyCreated = false
    local existingDaily = bucket.daily[dayKey]
    if type(existingDaily) ~= "table" or existingDaily.date ~= dayKey then
        local aggregate = self:BuildDailyAggregate(normalized, now, seenOrReason)
        if aggregate then
            bucket.daily[dayKey] = aggregate
            dailyCreated = true
        end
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
function Observations:RecordRoster(members, expectedTotal)
    if type(members) ~= "table" or type(expectedTotal) ~= "number" or expectedTotal <= 0 then
        return false, "incomplete_snapshot"
    end
    return self:RecordSnapshot({
        isComplete = true,
        expectedTotal = expectedTotal,
        members = members,
    })
end

-- One bounded login collection. GUILD_ROSTER_UPDATE is noisy, so this frame
-- reads only while a single login/guild-change request is pending. It never
-- requests a roster in response to every event.
local collectorFrame = CreateFrame("Frame")
local collectorActive = false
local collectorScope = nil
local collectorLastScope = nil
local collectorAttempts = 0
local collectorSamples = 0
local collectorPrevious = nil
local collectorStable = 0
local MAX_COLLECTOR_ATTEMPTS = 2
local MAX_COLLECTOR_SAMPLES = 4

local function requestCollectorRoster()
    if not IsInGuild or not IsInGuild() then return false end
    if C_GuildInfo and type(C_GuildInfo.GuildRoster) == "function" then
        C_GuildInfo.GuildRoster()
        return true
    end
    if type(GuildRoster) == "function" then
        GuildRoster()
        return true
    end
    return false
end

local function resetCollector()
    collectorActive = false
    collectorScope = nil
    collectorAttempts = 0
    collectorSamples = 0
    collectorPrevious = nil
    collectorStable = 0
end

local function startCollector()
    if not IsInGuild or not IsInGuild() then
        resetCollector()
        collectorLastScope = nil
        return
    end
    local scope = Observations:GetScopeKey()
    if collectorActive then
        if not scope or scope == collectorScope then return end
        if collectorScope == false then
            collectorScope = scope
            collectorLastScope = scope
            return
        end
    end
    if scope and scope == collectorLastScope then return end

    resetCollector()
    if not scope then collectorLastScope = nil end
    if requestCollectorRoster() then
        collectorActive = true
        collectorScope = scope or false
        collectorLastScope = scope
        collectorAttempts = 1
    end
end

local function readCollectorSnapshot()
    if type(GetNumGuildMembers) ~= "function" or type(GetGuildRosterInfo) ~= "function" then
        return nil
    end
    local total = GetNumGuildMembers()
    total = tonumber(total) or 0
    if total <= 0 then return nil end
    local members = {}
    for index = 1, total do
        local name, rankName, rankIndex, level, className, zone, _, _, isOnline, _, classFile = GetGuildRosterInfo(index)
        if type(name) ~= "string" or name == "" then
            return nil
        end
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

local function sameCollectorSnapshot(a, b)
    if type(a) ~= "table" or type(b) ~= "table" or #a ~= #b then return false end
    for i = 1, #a do
        local x, y = a[i], b[i]
        if x.name ~= y.name or x.rank ~= y.rank or x.rankIndex ~= y.rankIndex
            or x.level ~= y.level or x.classFile ~= y.classFile
            or x.isOnline ~= y.isOnline or x.zone ~= y.zone then
            return false
        end
    end
    return true
end

local function onCollectorRosterUpdate(canRequestRosterUpdate)
    if not collectorActive then return end
    if not IsInGuild or not IsInGuild() then
        resetCollector()
        collectorLastScope = nil
        return
    end
    local scope = Observations:GetScopeKey()
    if not scope then return end
    if collectorScope == false then
        collectorScope = scope
        collectorLastScope = scope
    elseif scope ~= collectorScope then
        startCollector()
        return
    end

    collectorSamples = collectorSamples + 1
    local members, total = readCollectorSnapshot()
    if members then
        if sameCollectorSnapshot(collectorPrevious, members) then
            collectorStable = collectorStable + 1
        else
            collectorPrevious = members
            collectorStable = 1
        end
        if collectorStable >= 2 then
            Observations:RecordRoster(members, total)
            resetCollector()
            return
        end
    else
        collectorPrevious = nil
        collectorStable = 0
        if canRequestRosterUpdate == true and collectorAttempts < MAX_COLLECTOR_ATTEMPTS then
            if requestCollectorRoster() then collectorAttempts = collectorAttempts + 1 end
        end
    end

    -- Do not keep scanning a large guild indefinitely if the login stream
    -- never stabilizes. The visible roster path remains an opportunistic source.
    if collectorSamples >= MAX_COLLECTOR_SAMPLES then
        resetCollector()
    end
end

collectorFrame:RegisterEvent("PLAYER_LOGIN")
collectorFrame:RegisterEvent("PLAYER_GUILD_UPDATE")
collectorFrame:RegisterEvent("GUILD_ROSTER_UPDATE")
collectorFrame:SetScript("OnEvent", function(_, event, ...)
    if event == "PLAYER_LOGIN" then
        startCollector()
    elseif event == "PLAYER_GUILD_UPDATE" then
        local scope = Observations:GetScopeKey()
        if not scope then
            if not IsInGuild or not IsInGuild() then
                resetCollector()
                collectorLastScope = nil
            elseif not collectorActive then
                startCollector()
            end
        elseif collectorActive and collectorScope == false then
            collectorScope = scope
            collectorLastScope = scope
        elseif scope ~= collectorScope and scope ~= collectorLastScope then
            startCollector()
        end
    elseif event == "GUILD_ROSTER_UPDATE" then
        onCollectorRosterUpdate(...)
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
