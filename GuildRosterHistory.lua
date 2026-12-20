local OldKraken = _G.OldKraken
if not OldKraken then return end

local History = {}
OldKraken.GuildRosterHistory = History

local function T(text)
    if OldKraken and OldKraken.Translate then return OldKraken.Translate(text) end
    return text
end

local MAX_ENTRIES = 500
local QUERY_THROTTLE_SECONDS = 60
local AGE_TOLERANCE_SECONDS = 7200
local VISIBLE_ROWS = 11
local ROW_HEIGHT = 40

local EVENT_LABELS = {
    invite = "Запрошення",
    join = "Вступ",
    promote = "Підвищення",
    demote = "Пониження",
    remove = "Виключення",
    quit = "Вихід",
}

local EVENT_COLORS = {
    invite = {0.55, 0.78, 0.98},
    join = {0.35, 0.85, 0.45},
    promote = {0.92, 0.78, 0.30},
    demote = {0.92, 0.58, 0.28},
    remove = {0.92, 0.35, 0.35},
    quit = {0.75, 0.75, 0.80},
}

local lastSeenScopeKey = nil
local pendingScopeKey = nil
local requestState = "idle" -- "idle" | "pending" | "completed" | "stale"
local uiFrame = nil
local uiRows = {}
local uiScroll = nil
local uiEmptyText = nil
local uiStatusText = nil
local uiSearchBox = nil
local uiSearchHint = nil
local uiFilterChips = {}
local activeFilter = "all"
local activeSearch = ""
local filteredEntries = {}
local embeddedHost = nil
local embeddedShowFn = nil
local cachedClassMap = nil
local cachedClassScope = nil
local cachedClassAt = 0

local function getNow()
    if type(GetServerTime) == "function" then
        local t = GetServerTime()
        if type(t) == "number" and t > 0 then return math.floor(t) end
    end
    if type(time) == "function" then
        local t = time()
        if type(t) == "number" and t > 0 then return math.floor(t) end
    end
    return nil
end

local function getScopeKey()
    if type(IsInGuild) == "function" and not IsInGuild() then return nil end
    local guild = type(GetGuildInfo) == "function" and GetGuildInfo("player") or nil
    if type(guild) ~= "string" or guild == "" then return nil end
    local realm = ""
    if OldKraken.Database and type(OldKraken.Database.GetRealmScope) == "function" then
        realm = OldKraken.Database.GetRealmScope()
    elseif type(GetRealmName) == "function" then
        realm = GetRealmName() or ""
    end
    if type(realm) ~= "string" or realm == "" then return nil end
    return realm .. "\001" .. guild
end

local function getBucket(scopeKey)
    if not scopeKey or not OldKraken.DB then return nil end
    if type(OldKraken.DB.roster) ~= "table" then OldKraken.DB.roster = {} end
    if type(OldKraken.DB.roster.history) ~= "table" then OldKraken.DB.roster.history = {} end
    local bucket = OldKraken.DB.roster.history[scopeKey]
    if type(bucket) ~= "table" then
        bucket = {
            entries = {},
            lastSnapshot = {},
            lastQueryAt = 0,
            lastSnapshotAt = 0,
        }
        OldKraken.DB.roster.history[scopeKey] = bucket
    else
        if type(bucket.entries) ~= "table" then bucket.entries = {} end
        if type(bucket.lastSnapshot) ~= "table" then bucket.lastSnapshot = {} end
        if type(bucket.lastQueryAt) ~= "number" then bucket.lastQueryAt = 0 end
        if type(bucket.lastSnapshotAt) ~= "number" then bucket.lastSnapshotAt = 0 end
    end
    return bucket
end

local function computeEventTime(now, year, month, day, hour)
    local y = tonumber(year) or 0
    local m = tonumber(month) or 0
    local d = tonumber(day) or 0
    local h = tonumber(hour) or 0
    if y == 0 and m == 0 and d == 0 and h == 0 then
        return nil, "detection", 0
    end
    local ageHours = ((y * 365 + m * 30 + d) * 24) + h
    if ageHours < 0 then ageHours = 0 end
    local approxTs = now - ageHours * 3600
    return approxTs, "hour", ageHours
end

local function itemsMatch(prevItem, currItem, lastSnapshotAt, now)
    if type(prevItem) ~= "table" or type(currItem) ~= "table" then return false end
    if prevItem.eventType ~= currItem.eventType then return false end
    if (prevItem.player1 or "") ~= (currItem.player1 or "") then return false end
    if (prevItem.player2 or "") ~= (currItem.player2 or "") then return false end
    if (prevItem.rank or "") ~= (currItem.rank or "") then return false end

    -- An event's relative age cannot decrease between consecutive snapshots (1h tolerance for rounding).
    local prevAge = tonumber(prevItem.ageHours) or 0
    local currAge = tonumber(currItem.ageHours) or 0
    if currAge + 1 < prevAge then return false end

    local refAt = tonumber(lastSnapshotAt) or now
    if prevItem.approxTs ~= nil and currItem.approxTs ~= nil then
        -- Both events have hour-level approxTs: allow +/- 2h drift from relative-age hour rounding.
        return math.abs(currItem.approxTs - prevItem.approxTs) <= AGE_TOLERANCE_SECONDS
    elseif prevItem.approxTs == nil and currItem.approxTs == nil then
        -- Both events are < 1h old: only match if snapshots were taken within the 2h window.
        return (now - refAt) <= AGE_TOLERANCE_SECONDS
    elseif prevItem.approxTs == nil and currItem.approxTs ~= nil then
        -- Event aged from < 1h (detection-only) to >= 1h: approxTs must fall near lastSnapshotAt.
        return currItem.approxTs >= refAt - AGE_TOLERANCE_SECONDS and currItem.approxTs <= refAt + 3600
    end
    -- An event that already had >= 1h approxTs cannot revert to < 1h old.
    return false
end

local function findMaxSuffixPrefixOverlap(prevSnap, currSnap, lastSnapshotAt, now)
    local pn = #prevSnap
    local cn = #currSnap
    local maxK = math.min(pn, cn)
    for k = maxK, 1, -1 do
        local matched = true
        for i = 1, k do
            if not itemsMatch(prevSnap[pn - k + i], currSnap[i], lastSnapshotAt, now) then
                matched = false
                break
            end
        end
        if matched then return k end
    end
    return 0
end

local function findMaxPrefixSuffixOverlap(prevSnap, currSnap, lastSnapshotAt, now)
    local pn = #prevSnap
    local cn = #currSnap
    local maxK = math.min(pn, cn)
    for k = maxK, 1, -1 do
        local matched = true
        for i = 1, k do
            if not itemsMatch(prevSnap[i], currSnap[cn - k + i], lastSnapshotAt, now) then
                matched = false
                break
            end
        end
        if matched then return k end
    end
    return 0
end

local function itemsEquivalent(a, b)
    if type(a) ~= "table" or type(b) ~= "table" then return false end
    return a.eventType == b.eventType
        and (a.player1 or "") == (b.player1 or "")
        and (a.player2 or "") == (b.player2 or "")
        and (a.rank or "") == (b.rank or "")
end

local function slicesEquivalent(a, b)
    if #a ~= #b then return false end
    for i = 1, #a do
        if not itemsEquivalent(a[i], b[i]) then return false end
    end
    return true
end

local function findBestAlignedShift(prevSnap, currSnap, lastSnapshotAt, now)
    local pn = #prevSnap
    local cn = #currSnap
    local overlapA = findMaxSuffixPrefixOverlap(prevSnap, currSnap, lastSnapshotAt, now)
    local overlapB = findMaxPrefixSuffixOverlap(prevSnap, currSnap, lastSnapshotAt, now)

    -- Exact full-snapshot match (same length, 1-to-1 overlap): no new events.
    if (overlapA == pn and overlapA == cn) or (overlapB == pn and overlapB == cn) then
        return "none", 0
    end

    -- For large logs (>= 5 entries), tolerate isolated server-side mutations/hour-boundary quirks
    -- inside an otherwise aligned shifted snapshot so one mismatch never re-adds 99 old entries.
    -- Never return "none" from heuristic alignment: only exact 1-to-1 full match above may skip all entries.
    if math.min(pn, cn) >= 5 then
        local bestDir, bestVal, bestMatches, bestTied = nil, 0, 0, false
        -- Prepend-at-front: prev[i] matches curr[shift + i], shift >= 1 (new items at 1..shift)
        for shift = 1, cn - 3 do
            local len = math.min(pn, cn - shift)
            if len >= 3 then
                local matches, run, maxRun = 0, 0, 0
                for i = 1, len do
                    if itemsMatch(prevSnap[i], currSnap[shift + i], lastSnapshotAt, now) then
                        matches = matches + 1
                        run = run + 1
                        if run > maxRun then maxRun = run end
                    else
                        run = 0
                    end
                end
                if maxRun >= 3 and matches * 5 >= len * 4 then
                    if matches > bestMatches then
                        bestDir, bestVal, bestMatches, bestTied = "prepend", cn - shift, matches, false
                    elseif matches == bestMatches then
                        bestTied = true
                    end
                end
            end
        end
        -- Append-at-end: prev[pn - len + i] matches curr[i], len < cn (new items at len+1..cn)
        for len = math.min(pn, cn - 1), 3, -1 do
            local matches, run, maxRun = 0, 0, 0
            for i = 1, len do
                if itemsMatch(prevSnap[pn - len + i], currSnap[i], lastSnapshotAt, now) then
                    matches = matches + 1
                    run = run + 1
                    if run > maxRun then maxRun = run end
                else
                    run = 0
                end
            end
            if maxRun >= 3 and matches * 5 >= len * 4 then
                if matches > bestMatches then
                    bestDir, bestVal, bestMatches, bestTied = "append", len, matches, false
                elseif matches == bestMatches then
                    bestTied = true
                end
            end
        end
        if pn == cn then
            local matches, run, maxRun = 0, 0, 0
            for i = 1, pn do
                if itemsMatch(prevSnap[i], currSnap[i], lastSnapshotAt, now) then
                    matches = matches + 1
                    run = run + 1
                    if run > maxRun then maxRun = run end
                else
                    run = 0
                end
            end
            if maxRun >= 3 and matches * 5 >= pn * 4 then
                if matches > bestMatches then
                    bestDir, bestVal, bestMatches, bestTied = "same", pn, matches, false
                elseif matches == bestMatches then
                    bestTied = true
                end
            end
        end
        if not bestTied and bestDir ~= nil then
            return bestDir, bestVal
        end
    end

    return nil, overlapA, overlapB
end

local function diffSnapshots(prevSnap, currSnap, lastSnapshotAt, now)
    local newItems = {}
    if #currSnap == 0 then return newItems end
    if #prevSnap == 0 then
        for i = 1, #currSnap do table.insert(newItems, currSnap[i]) end
        return newItems
    end

    local dir, valA, valB = findBestAlignedShift(prevSnap, currSnap, lastSnapshotAt, now)
    if dir == "none" then
        return newItems
    elseif dir == "same" then
        for i = 1, #currSnap do
            if not itemsMatch(prevSnap[i], currSnap[i], lastSnapshotAt, now)
                and not itemsEquivalent(prevSnap[i], currSnap[i]) then
                table.insert(newItems, currSnap[i])
            end
        end
        return newItems
    elseif dir == "prepend" then
        local newCount = #currSnap - valA
        for i = newCount, 1, -1 do table.insert(newItems, currSnap[i]) end
        return newItems
    elseif dir == "append" then
        for i = valA + 1, #currSnap do table.insert(newItems, currSnap[i]) end
        return newItems
    end

    local overlapA, overlapB = valA, valB

    -- When both directions produce equal non-zero overlap, check if the resulting new slices differ.
    -- If they differ, the alignment is ambiguous: conservatively keep all currSnap entries.
    if overlapA > 0 and overlapA == overlapB then
        local sliceA = {}
        for i = overlapA + 1, #currSnap do table.insert(sliceA, currSnap[i]) end
        local sliceB = {}
        for i = #currSnap - overlapB, 1, -1 do table.insert(sliceB, currSnap[i]) end
        if not slicesEquivalent(sliceA, sliceB) then
            for i = 1, #currSnap do table.insert(newItems, currSnap[i]) end
            return newItems
        end
        return sliceA
    end

    if overlapB > overlapA then
        local newCount = #currSnap - overlapB
        for i = newCount, 1, -1 do
            table.insert(newItems, currSnap[i])
        end
        return newItems
    end

    for i = overlapA + 1, #currSnap do
        table.insert(newItems, currSnap[i])
    end
    return newItems
end

local function trimEntries(entries)
    local count = #entries
    if count <= MAX_ENTRIES then return end
    local excess = count - MAX_ENTRIES
    for i = 1, MAX_ENTRIES do
        entries[i] = entries[i + excess]
    end
    for i = MAX_ENTRIES + 1, count do
        entries[i] = nil
    end
end

function History:ComputeEventTime(now, year, month, day, hour)
    return computeEventTime(now, year, month, day, hour)
end

function History:GetRequestState()
    return requestState, pendingScopeKey
end

function History:GetEntries(scopeOverride)
    local scopeKey = scopeOverride or getScopeKey()
    local bucket = getBucket(scopeKey)
    if not bucket then return {} end
    local copy = {}
    for i = 1, #bucket.entries do
        copy[i] = bucket.entries[i]
    end
    return copy
end

function History:GetEntriesCached(scopeOverride)
    local scopeKey = scopeOverride or getScopeKey()
    if not scopeKey or not OldKraken.DB then return {} end
    local roster = OldKraken.DB.roster
    if type(roster) ~= "table" or type(roster.history) ~= "table" then return {} end
    local bucket = roster.history[scopeKey]
    if type(bucket) ~= "table" or type(bucket.entries) ~= "table" then return {} end
    local copy = {}
    for i = 1, #bucket.entries do
        copy[i] = bucket.entries[i]
    end
    return copy
end

function History:RequestLog()
    local scopeKey = getScopeKey()
    local bucket = getBucket(scopeKey)
    if not bucket then return false, "no_guild" end
    if type(QueryGuildEventLog) ~= "function" then return false, "unavailable" end

    local now = getNow()
    if not now then return false, "no_time" end

    -- Protect against server/system clock rollback: never lock out queries longer than 60s.
    if bucket.lastQueryAt > now then
        bucket.lastQueryAt = 0
    end
    if bucket.lastQueryAt > 0 and (now - bucket.lastQueryAt) < QUERY_THROTTLE_SECONDS then
        return false, "throttled"
    end

    bucket.lastQueryAt = now
    lastSeenScopeKey = scopeKey
    pendingScopeKey = scopeKey
    requestState = "pending"
    QueryGuildEventLog()
    return true
end

function History:ProcessEventLog()
    if requestState ~= "pending" then
        return 0
    end
    local scopeKey = getScopeKey()
    if not scopeKey or (pendingScopeKey ~= nil and pendingScopeKey ~= scopeKey) then
        requestState = "stale"
        pendingScopeKey = nil
        return 0
    end

    local bucket = getBucket(scopeKey)
    if not bucket then
        requestState = "stale"
        pendingScopeKey = nil
        return 0
    end
    if type(GetNumGuildEvents) ~= "function" or type(GetGuildEventInfo) ~= "function" then
        requestState = "stale"
        pendingScopeKey = nil
        return 0
    end

    local now = getNow()
    if not now then
        requestState = "stale"
        pendingScopeKey = nil
        return 0
    end

    local numEvents = tonumber(GetNumGuildEvents()) or 0
    local currSnap = {}
    for i = 1, numEvents do
        local eventType, player1, player2, rank, year, month, day, hour = GetGuildEventInfo(i)
        if type(eventType) == "string" and eventType ~= "" and type(player1) == "string" and player1 ~= "" then
            local approxTs, timePrecision, ageHours = computeEventTime(now, year, month, day, hour)
            table.insert(currSnap, {
                eventType = eventType,
                player1 = player1,
                player2 = type(player2) == "string" and player2 or nil,
                rank = type(rank) == "string" and rank or nil,
                approxTs = approxTs,
                timePrecision = timePrecision,
                ageHours = ageHours,
                seenAt = now,
            })
        end
    end

    local newItems = diffSnapshots(bucket.lastSnapshot, currSnap, bucket.lastSnapshotAt, now)
    for i = 1, #newItems do
        local item = newItems[i]
        table.insert(bucket.entries, {
            eventType = item.eventType,
            player1 = item.player1,
            player2 = item.player2,
            rank = item.rank,
            seenAt = item.seenAt,
            approxTs = item.approxTs,
            timePrecision = item.timePrecision,
        })
    end
    trimEntries(bucket.entries)

    if #currSnap > 0 then
        bucket.lastSnapshot = currSnap
        bucket.lastSnapshotAt = now
    end
    requestState = "completed"
    pendingScopeKey = nil

    if uiFrame and uiFrame:IsShown() then
        History:RenderUI()
    end
    return #newItems
end

local EVENT_BADGE_KIND = {
    invite = "info",
    join = "success",
    promote = "warning",
    demote = "danger",
    remove = "danger",
    quit = "danger",
}

local function formatEntryTime(entry)
    local fmt = type(date) == "function" and date or nil
    if entry.timePrecision == "hour" and type(entry.approxTs) == "number" and entry.approxTs > 0 then
        local s = fmt and ("~" .. fmt("%d.%m %H:%M", entry.approxTs)) or ("~" .. tostring(entry.approxTs))
        return s, T("Журнал (година)")
    end
    local seen = tonumber(entry.seenAt) or 0
    if seen <= 0 then return "? *", T("Виявлено") end
    local s = fmt and (fmt("%d.%m %H:%M", seen) .. " *") or (tostring(seen) .. " *")
    return s, T("Час виявлення")
end

local function matchesFilter(entry)
    if activeFilter == "join" and entry.eventType ~= "join" then return false end
    if activeFilter == "leave" and entry.eventType ~= "quit" and entry.eventType ~= "remove" then return false end
    if activeFilter == "rank" and entry.eventType ~= "promote" and entry.eventType ~= "demote" then return false end
    if activeFilter == "invite" and entry.eventType ~= "invite" then return false end
    if activeSearch ~= "" then
        local q = string.lower(activeSearch)
        local p1 = string.lower(entry.player1 or "")
        local p2 = string.lower(entry.player2 or "")
        local rk = string.lower(entry.rank or "")
        if not string.find(p1, q, 1, true) and not string.find(p2, q, 1, true) and not string.find(rk, q, 1, true) then
            return false
        end
    end
    return true
end

local function formatEntryColumns(entry)
    local et = entry.eventType
    local p1 = entry.player1 or ""
    local p2 = entry.player2
    local rk = entry.rank
    if et == "invite" then
        local target = (p2 and p2 ~= "") and p2 or p1
        local actor = (p2 and p2 ~= "" and p1 ~= "") and (T("від ") .. p1) or ""
        local desc = T("Запрошено до гільдії")
        return target, actor, desc
    elseif et == "join" then
        local desc = T("Приєднався до гільдії") .. (rk and rk ~= "" and (" (" .. rk .. ")") or "")
        return p1, "", desc
    elseif et == "quit" then
        local desc = T("Гравець залишив гільдію") .. (rk and rk ~= "" and (" (" .. rk .. ")") or "")
        return p1, "", desc
    elseif et == "remove" then
        local target = (p2 and p2 ~= "") and p2 or p1
        local actor = (p2 and p2 ~= "" and p1 ~= "") and (T("від ") .. p1) or ""
        local desc = T("Виключено з гільдії") .. (rk and rk ~= "" and (" (" .. rk .. ")") or "")
        return target, actor, desc
    elseif et == "promote" or et == "demote" then
        local target = (p2 and p2 ~= "") and p2 or p1
        local actor = (p2 and p2 ~= "" and p1 ~= "") and (T("від ") .. p1) or ""
        local prefix = et == "promote" and T("Підвищення") or T("Пониження")
        local desc = prefix .. (rk and rk ~= "" and (": " .. rk) or "")
        return target, actor, desc
    end
    local desc = (p2 and p2 ~= "") and p2 or ""
    if rk and rk ~= "" then desc = desc ~= "" and (desc .. " (" .. rk .. ")") or rk end
    return p1, "", desc
end

local function getClassLookup()
    local scopeKey = getScopeKey()
    local now = getNow() or 0
    if cachedClassMap and cachedClassScope == scopeKey and (now - cachedClassAt) < 30 and now >= cachedClassAt then
        return cachedClassMap
    end
    local map = {}
    if type(GetNumGuildMembers) == "function" and type(GetGuildRosterInfo) == "function" then
        local count = tonumber((GetNumGuildMembers())) or 0
        for i = 1, count do
            local fullName, _, _, _, _, _, _, _, _, _, classFile = GetGuildRosterInfo(i)
            if type(fullName) == "string" and fullName ~= "" and type(classFile) == "string" and classFile ~= "" then
                map[fullName] = classFile
                local short = string.match(fullName, "^([^%-]+)")
                if short and short ~= "" and not map[short] then
                    map[short] = classFile
                end
            end
        end
    end
    cachedClassMap = map
    cachedClassScope = scopeKey
    cachedClassAt = now
    return map
end

function History:RenderUI()
    if not uiFrame then return end
    local classLookup = getClassLookup()
    local entries = History:GetEntries()
    if type(wipe) == "function" then
        wipe(filteredEntries)
    else
        for i = #filteredEntries, 1, -1 do filteredEntries[i] = nil end
    end
    for i = #entries, 1, -1 do
        if matchesFilter(entries[i]) then
            filteredEntries[#filteredEntries + 1] = entries[i]
        end
    end

    local total = #entries
    local shownCount = #filteredEntries
    if uiStatusText then
        uiStatusText:SetText(string.format(T("Показано %d з %d (ліміт %d)  -  * за часом виявлення"), shownCount, total, MAX_ENTRIES))
    end
    if uiEmptyText then
        uiEmptyText:SetShown(shownCount == 0)
    end

    for key, chip in pairs(uiFilterChips) do
        if chip.SetActive then
            chip:SetActive(activeFilter == key)
        end
    end

    local offset = 0
    if uiScroll and type(FauxScrollFrame_GetOffset) == "function" then
        if type(FauxScrollFrame_Update) == "function" then
            FauxScrollFrame_Update(uiScroll, shownCount, VISIBLE_ROWS, ROW_HEIGHT)
        end
        offset = FauxScrollFrame_GetOffset(uiScroll) or 0
    end

    for i = 1, VISIBLE_ROWS do
        local row = uiRows[i]
        local entry = filteredEntries[offset + i]
        if entry then
            local label = T(EVENT_LABELS[entry.eventType] or entry.eventType or "?")
            if row.badge and row.badge.SetLabel then
                row.badge:SetKind(EVENT_BADGE_KIND[entry.eventType] or "neutral")
                row.badge:SetLabel(label)
            elseif row.typeText then
                row.typeText:SetText(label)
                local c = EVENT_COLORS[entry.eventType]
                if c then row.typeText:SetTextColor(c[1], c[2], c[3]) else row.typeText:SetTextColor(0.85, 0.85, 0.85) end
            end

            local target, actor, desc = formatEntryColumns(entry)
            row.playerText:SetText(target)
            if row.playerText.SetTextColor then
                local cf = classLookup[target]
                local cc = cf and RAID_CLASS_COLORS and RAID_CLASS_COLORS[cf]
                if cc then
                    row.playerText:SetTextColor(cc.r, cc.g, cc.b)
                else
                    row.playerText:SetTextColor(0.95, 0.95, 0.95)
                end
            end
            if row.playerText.ClearAllPoints then
                row.playerText:ClearAllPoints()
                if actor ~= "" then
                    row.playerText:SetPoint("TOPLEFT", row, "TOPLEFT", 112, -3)
                else
                    row.playerText:SetPoint("LEFT", row, "LEFT", 112, 0)
                end
            end
            if row.actorText then row.actorText:SetText(actor) end
            if row.descText then
                row.descText:SetText(desc)
                if row.descText.SetTextColor then
                    if entry.eventType == "promote" then
                        row.descText:SetTextColor(0.45, 0.90, 0.55)
                    elseif entry.eventType == "demote" then
                        row.descText:SetTextColor(0.95, 0.52, 0.45)
                    else
                        row.descText:SetTextColor(0.86, 0.89, 0.94)
                    end
                end
            end

            local timeStr, precStr = formatEntryTime(entry)
            row.timeText:SetText(timeStr)
            if row.precText then row.precText:SetText(precStr) end
            row:Show()
        else
            row:Hide()
        end
    end
end

local function populatePanel(container, panelWidth, panelHeight)
    local isEmbedded = panelWidth >= 880
    local topY = isEmbedded and -13 or -46
    local listTop = isEmbedded and -76 or -84
    local listWidth = isEmbedded and panelWidth or (panelWidth - 32)
    local listHeight = isEmbedded and (panelHeight - 76) or (panelHeight - 122)
    local listLeft = isEmbedded and 0 or 16

    if isEmbedded then
        if OldKraken.UIStyle and OldKraken.UIStyle.Panel then
            OldKraken.UIStyle.Panel(container, 0, 0, panelWidth, 60)
            OldKraken.UIStyle.Panel(container, 0, listTop, listWidth, listHeight)
        end
    else
        if OldKraken.UIStyle and OldKraken.UIStyle.Panel then
            OldKraken.UIStyle.Panel(container, listLeft, listTop, listWidth, listHeight)
        end
    end

    local refreshBtn = CreateFrame("Button", "OldKrakenRosterHistoryRefreshBtn", container, "UIPanelButtonTemplate")
    if OldKraken.UIStyle and OldKraken.UIStyle.Button then
        OldKraken.UIStyle.Button(refreshBtn, nil, {rounded = true})
    end
    refreshBtn:SetSize(124, isEmbedded and 32 or 26)
    refreshBtn:SetPoint("TOPRIGHT", container, "TOPRIGHT", -14, topY)
    refreshBtn:SetText(T("Оновити журнал"))
    refreshBtn:SetScript("OnClick", function()
        History:RequestLog()
        History:RenderUI()
    end)

    local searchBox = CreateFrame("EditBox", "OldKrakenRosterHistorySearch", container, "InputBoxTemplate")
    if OldKraken.UIStyle and OldKraken.UIStyle.Input then
        OldKraken.UIStyle.Input(searchBox, {rounded = true})
    end
    searchBox:SetSize(isEmbedded and 220 or 190, isEmbedded and 32 or 26)
    searchBox:SetPoint("TOPLEFT", container, "TOPLEFT", 14, topY)
    searchBox:SetAutoFocus(false)
    local searchHint = searchBox:CreateFontString(nil, "OVERLAY", "GameFontHighlightSmall")
    searchHint:SetPoint("LEFT", searchBox, "LEFT", 10, 0)
    searchHint:SetText(T("Пошук за іменем гравця..."))
    if OldKraken.UIStyle and OldKraken.UIStyle.Colors and OldKraken.UIStyle.Colors.mutedText then
        local m = OldKraken.UIStyle.Colors.mutedText
        searchHint:SetTextColor(m[1], m[2], m[3])
    end
    searchBox:SetScript("OnEditFocusGained", function() searchHint:SetShown(false) end)
    searchBox:SetScript("OnEditFocusLost", function(self) searchHint:SetShown((self:GetText() or "") == "") end)
    searchBox:SetScript("OnTextChanged", function(self)
        activeSearch = self:GetText() or ""
        local focused = type(self.HasFocus) == "function" and self:HasFocus()
        searchHint:SetShown(not focused and activeSearch == "")
        if uiScroll and type(FauxScrollFrame_SetOffset) == "function" then
            FauxScrollFrame_SetOffset(uiScroll, 0)
            local sb = uiScroll.ScrollBar or _G["OldKrakenRosterHistoryScrollScrollBar"]
            if sb and type(sb.SetValue) == "function" then sb:SetValue(0) end
        end
        History:RenderUI()
    end)
    searchBox:SetScript("OnEscapePressed", function(self) self:ClearFocus() end)
    if OldKraken.ChatLayoutSwitcher and type(OldKraken.ChatLayoutSwitcher.HookEditBox) == "function" then
        OldKraken.ChatLayoutSwitcher:HookEditBox(searchBox)
    end
    uiSearchBox = searchBox
    uiSearchHint = searchHint

    local chipDefs = {
        {"all", T("Усі"), 48},
        {"join", T("Вступ"), 64},
        {"leave", T("Вихід / Кік"), 92},
        {"rank", T("Зміна рангу"), 100},
        {"invite", T("Запрошення"), 100},
    }
    local chipX = isEmbedded and 246 or 214
    local chipH = isEmbedded and 32 or 26
    for _, def in ipairs(chipDefs) do
        local key, label, width = def[1], def[2], def[3]
        if OldKraken.UIStyle and OldKraken.UIStyle.Chip then
            local chip = OldKraken.UIStyle.Chip(container, label, {rounded = true, width = width, height = chipH})
            chip:SetPoint("TOPLEFT", container, "TOPLEFT", chipX, topY)
            chip:SetScript("OnClick", function()
                activeFilter = key
                if uiScroll and type(FauxScrollFrame_SetOffset) == "function" then
                    FauxScrollFrame_SetOffset(uiScroll, 0)
                end
                History:RenderUI()
            end)
            uiFilterChips[key] = chip
        end
        chipX = chipX + width + 6
    end

    local listPanel = CreateFrame("Frame", nil, container)
    listPanel:SetPoint("TOPLEFT", container, "TOPLEFT", listLeft, listTop)
    listPanel:SetSize(listWidth, listHeight)

    local statusText = container:CreateFontString(nil, "OVERLAY", "GameFontHighlightSmall")
    statusText:SetPoint("BOTTOMLEFT", container, "BOTTOMLEFT", 16, 12)
    statusText:SetJustifyH("LEFT")
    if OldKraken.UIStyle and OldKraken.UIStyle.Colors and OldKraken.UIStyle.Colors.mutedText then
        local m = OldKraken.UIStyle.Colors.mutedText
        statusText:SetTextColor(m[1], m[2], m[3])
    end
    uiStatusText = statusText

    local emptyText = listPanel:CreateFontString(nil, "OVERLAY", "GameFontHighlight")
    emptyText:SetPoint("CENTER", listPanel, "CENTER", 0, 0)
    emptyText:SetText(T("Записів змін складу ще немає."))
    uiEmptyText = emptyText

    local scroll = CreateFrame("ScrollFrame", "OldKrakenRosterHistoryScroll", listPanel, "FauxScrollFrameTemplate")
    scroll:SetPoint("TOPLEFT", listPanel, "TOPLEFT", 4, -8)
    scroll:SetPoint("BOTTOMRIGHT", listPanel, "BOTTOMRIGHT", -26, 32)
    if OldKraken.UIStyle and OldKraken.UIStyle.ScrollBar then OldKraken.UIStyle.ScrollBar(scroll) end
    local syncingScroll = false
    local function syncScrollBar(offsetRows)
        local sb = uiScroll and (uiScroll.ScrollBar or _G["OldKrakenRosterHistoryScrollScrollBar"])
        if sb and type(sb.SetValue) == "function" then
            local target = (offsetRows or 0) * ROW_HEIGHT
            if type(sb.GetValue) ~= "function" or math.abs((sb:GetValue() or 0) - target) > 0.5 then
                syncingScroll = true
                sb:SetValue(target)
                syncingScroll = false
            end
        end
    end
    local function scrollHistory(_, delta)
        if OldKraken.UIHub and OldKraken.UIHub.HandleScaleWheel and OldKraken.UIHub:HandleScaleWheel(delta) then return end
        if not delta or delta == 0 then return end
        local total = #filteredEntries
        local maxOffset = math.max(0, total - VISIBLE_ROWS)
        local current = (type(FauxScrollFrame_GetOffset) == "function" and FauxScrollFrame_GetOffset(scroll)) or 0
        local nextOffset = math.max(0, math.min(maxOffset, current - (delta > 0 and 1 or -1) * 3))
        if nextOffset == current then return end
        if type(FauxScrollFrame_SetOffset) == "function" then
            FauxScrollFrame_SetOffset(scroll, nextOffset)
        end
        syncScrollBar(nextOffset)
        History:RenderUI()
    end
    if type(listPanel.EnableMouseWheel) == "function" then listPanel:EnableMouseWheel(true) end
    listPanel:SetScript("OnMouseWheel", scrollHistory)
    if type(scroll.EnableMouseWheel) == "function" then scroll:EnableMouseWheel(true) end
    scroll:SetScript("OnMouseWheel", scrollHistory)
    scroll:SetScript("OnVerticalScroll", function(self, offset)
        if syncingScroll then return end
        if type(FauxScrollFrame_OnVerticalScroll) == "function" then
            FauxScrollFrame_OnVerticalScroll(self, offset, ROW_HEIGHT, function() History:RenderUI() end)
        end
    end)
    uiScroll = scroll

    local rowWidth = listWidth - 40
    local descWidth = rowWidth - 490
    for i = 1, VISIBLE_ROWS do
        local row = CreateFrame("Frame", nil, listPanel)
        row:SetSize(rowWidth, ROW_HEIGHT - 4)
        row:SetPoint("TOPLEFT", listPanel, "TOPLEFT", 10, -10 - (i - 1) * ROW_HEIGHT)
        if type(row.EnableMouseWheel) == "function" then row:EnableMouseWheel(true) end
        row:SetScript("OnMouseWheel", scrollHistory)

        if i % 2 == 0 and row.CreateTexture then
            local bg = row:CreateTexture(nil, "BACKGROUND")
            bg:SetAllPoints(row)
            local z = OldKraken.UIStyle and OldKraken.UIStyle.Colors and OldKraken.UIStyle.Colors.zebra
            if bg.SetColorTexture then
                bg:SetColorTexture(z and z[1] or 1, z and z[2] or 1, z and z[3] or 1, z and z[4] or 0.035)
            end
        end

        if OldKraken.UIStyle and OldKraken.UIStyle.PillBadge then
            local badge = OldKraken.UIStyle.PillBadge(row, "", "neutral", {rounded = true, width = 96, height = 22})
            badge:SetPoint("LEFT", row, "LEFT", 4, 0)
            row.badge = badge
        else
            local typeText = row:CreateFontString(nil, "OVERLAY", "GameFontHighlightSmall")
            typeText:SetPoint("LEFT", row, "LEFT", 4, 0)
            typeText:SetWidth(96)
            typeText:SetJustifyH("LEFT")
            row.typeText = typeText
        end

        local playerText = row:CreateFontString(nil, "OVERLAY", "GameFontHighlight")
        playerText:SetPoint("TOPLEFT", row, "TOPLEFT", 112, -3)
        playerText:SetWidth(215)
        playerText:SetJustifyH("LEFT")
        if playerText.SetWordWrap then playerText:SetWordWrap(false) end
        row.playerText = playerText

        local actorText = row:CreateFontString(nil, "OVERLAY", "GameFontHighlightSmall")
        actorText:SetPoint("BOTTOMLEFT", row, "BOTTOMLEFT", 112, 3)
        actorText:SetWidth(215)
        actorText:SetJustifyH("LEFT")
        if actorText.SetWordWrap then actorText:SetWordWrap(false) end
        if OldKraken.UIStyle and OldKraken.UIStyle.Colors and OldKraken.UIStyle.Colors.mutedText then
            local m = OldKraken.UIStyle.Colors.mutedText
            actorText:SetTextColor(m[1], m[2], m[3])
        end
        row.actorText = actorText

        local descText = row:CreateFontString(nil, "OVERLAY", "GameFontHighlightSmall")
        descText:SetPoint("LEFT", row, "LEFT", 336, 0)
        descText:SetWidth(descWidth)
        descText:SetJustifyH("LEFT")
        if descText.SetWordWrap then descText:SetWordWrap(false) end
        row.descText = descText

        local timeText = row:CreateFontString(nil, "OVERLAY", "GameFontHighlightSmall")
        timeText:SetPoint("TOPRIGHT", row, "TOPRIGHT", -6, -3)
        timeText:SetWidth(145)
        timeText:SetJustifyH("RIGHT")
        row.timeText = timeText

        local precText = row:CreateFontString(nil, "OVERLAY", "GameFontHighlightSmall")
        precText:SetPoint("BOTTOMRIGHT", row, "BOTTOMRIGHT", -6, 3)
        precText:SetWidth(145)
        precText:SetJustifyH("RIGHT")
        if OldKraken.UIStyle and OldKraken.UIStyle.Colors and OldKraken.UIStyle.Colors.mutedText then
            local m = OldKraken.UIStyle.Colors.mutedText
            precText:SetTextColor(m[1], m[2], m[3])
        end
        row.precText = precText

        row:Hide()
        uiRows[i] = row
    end
end

local function createUI()
    if uiFrame then return uiFrame end
    local f = CreateFrame("Frame", "OldKrakenRosterHistoryFrame", UIParent)
    f:SetSize(820, 490)
    f:SetPoint("CENTER")
    f:SetFrameStrata("DIALOG")
    f:EnableMouse(true)
    f:SetMovable(true)
    f:RegisterForDrag("LeftButton")
    f:SetScript("OnDragStart", function(self) self:StartMoving() end)
    f:SetScript("OnDragStop", function(self) self:StopMovingOrSizing() end)
    if OldKraken.UIStyle and OldKraken.UIStyle.Window then
        OldKraken.UIStyle.Window(f)
    end

    local title = f:CreateFontString(nil, "OVERLAY", "GameFontNormalLarge")
    title:SetPoint("TOPLEFT", f, "TOPLEFT", 18, -12)
    title:SetText(T("Журнал змін складу гільдії"))
    if OldKraken.UIStyle and OldKraken.UIStyle.Colors and OldKraken.UIStyle.Colors.brandGold then
        local g = OldKraken.UIStyle.Colors.brandGold
        title:SetTextColor(g[1], g[2], g[3])
    end

    local closeBtn = CreateFrame("Button", nil, f, "UIPanelCloseButton")
    closeBtn:SetPoint("TOPRIGHT", f, "TOPRIGHT", -6, -6)
    closeBtn:SetScript("OnClick", function() f:Hide() end)

    populatePanel(f, 820, 490)

    if type(UISpecialFrames) == "table" then
        table.insert(UISpecialFrames, "OldKrakenRosterHistoryFrame")
    end

    uiFrame = f
    return f
end

function History:CreateEmbedded(hostFrame, onShowHistory)
    if embeddedHost then return embeddedHost end
    local p = CreateFrame("Frame", "OldKrakenRosterHistoryEmbedded", hostFrame)
    p:SetPoint("TOPLEFT", hostFrame, "TOPLEFT", 0, -46)
    p:SetSize(900, 561)
    if p.SetFrameLevel and hostFrame.GetFrameLevel then
        p:SetFrameLevel((hostFrame:GetFrameLevel() or 1) + 10)
    end
    p:EnableMouse(true)
    if p.CreateTexture then
        local bg = p:CreateTexture(nil, "BACKGROUND")
        bg:SetAllPoints(p)
        local c = OldKraken.UIStyle and OldKraken.UIStyle.Colors and OldKraken.UIStyle.Colors.window
        if bg.SetColorTexture then
            bg:SetColorTexture(c and c[1] or 0.025, c and c[2] or 0.035, c and c[3] or 0.055, 1)
        end
    end
    populatePanel(p, 900, 561)
    p:Hide()
    embeddedHost = p
    embeddedShowFn = onShowHistory
    uiFrame = p
    return p
end

function History:Show()
    if embeddedShowFn then
        if OldKraken.UIHub and type(OldKraken.UIHub.ShowPage) == "function" then
            OldKraken.UIHub:ShowPage("roster")
        end
        embeddedShowFn()
        self:RequestLog()
        self:RenderUI()
        return
    end
    local f = createUI()
    self:RequestLog()
    f:Show()
    self:RenderUI()
end

local eventFrame = CreateFrame("Frame")
eventFrame:RegisterEvent("PLAYER_ENTERING_WORLD")
eventFrame:RegisterEvent("GUILD_ROSTER_UPDATE")
eventFrame:RegisterEvent("GUILD_EVENT_LOG_UPDATE")
eventFrame:SetScript("OnEvent", function(_, event)
    local t0 = OldKraken and OldKraken.perfEnabled and type(debugprofilestop) == "function" and debugprofilestop() or nil
    if event == "PLAYER_ENTERING_WORLD" then
        History:RequestLog()
    elseif event == "GUILD_ROSTER_UPDATE" then
        local scopeKey = getScopeKey()
        if not scopeKey then
            lastSeenScopeKey = nil
        end
        if pendingScopeKey ~= nil and scopeKey ~= pendingScopeKey then
            requestState = "stale"
            pendingScopeKey = nil
        end
        if scopeKey and scopeKey ~= lastSeenScopeKey then
            History:RequestLog()
        end
    elseif event == "GUILD_EVENT_LOG_UPDATE" then
        History:ProcessEventLog()
    end
    if t0 and OldKraken.PerfRecord then OldKraken:PerfRecord("history.event", debugprofilestop() - t0) end
end)

if OldKraken.LocalizeTable then
    OldKraken.LocalizeTable(EVENT_LABELS)
end
