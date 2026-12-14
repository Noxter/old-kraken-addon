OldKraken = OldKraken or {}

local Module = {}
OldKraken.ItemLinkLocale = Module

local MAX_CACHE = 1024
local MAX_PENDING = 200
local PENDING_TTL = 30
local MAX_LATE = 200
local LATE_TTL = 120
-- Bound message/item associations like the existing late-item queue; old and
-- evicted Chattynator messages cannot retain entries beyond this window.
local MAX_CHAT_WAITS = 200
local CHAT_WAIT_TTL = 120

local cache = {}
local cacheOrder = {}
local cacheHead = 1
local cacheTail = 0
local cacheCount = 0

local pendingItems = {}
local pendingOrderId = {}
local pendingOrderTs = {}
local pendingOrderSeq = {}
local pendingHead = 1
local pendingTail = 0
local pendingCount = 0
local pendingSeq = 0

local lateItems = {}
local lateItemIds = {}
local lateById = {}
local lateOrderId = {}
local lateOrderTs = {}
local lateOrderSeq = {}
local lateHead = 1
local lateTail = 0
local lateCount = 0
local lateSeq = 0
local lateTimer = false
local readyFixes = {}
local readyFixCount = 0

local chatWaits = {} -- full item payload -> { [message ID] = timestamp }
local chatWaitIds = {} -- full item payload -> item ID
local chatWaitById = {} -- item ID -> { [full item payload] = true }
local chatWaitCount = 0
local modifierRegistered = false

local CHAT_EVENTS = {
    'CHAT_MSG_GUILD',
    'CHAT_MSG_OFFICER',
    'CHAT_MSG_PARTY',
    'CHAT_MSG_PARTY_LEADER',
    'CHAT_MSG_RAID',
    'CHAT_MSG_RAID_LEADER',
    'CHAT_MSG_RAID_WARNING',
    'CHAT_MSG_INSTANCE_CHAT',
    'CHAT_MSG_INSTANCE_CHAT_LEADER',
    'CHAT_MSG_WHISPER',
    'CHAT_MSG_WHISPER_INFORM',
    'CHAT_MSG_SAY',
    'CHAT_MSG_YELL',
    'CHAT_MSG_EMOTE',
    'CHAT_MSG_CHANNEL',
    'CHAT_MSG_BN_WHISPER',
    'CHAT_MSG_BN_WHISPER_INFORM',
    'CHAT_MSG_COMMUNITIES_CHANNEL',
    'CHAT_MSG_LOOT',
}

local function now()
    if type(GetTime) == 'function' then
        return GetTime()
    end
    return 0
end

local SUPPORTED_KINDS = {
    item = true,
    spell = true,
    enchant = true,
    quest = true,
}

local function hasSupportedLink(message)
    return message:find('|Hitem:', 1, true) ~= nil
        or message:find('|Hspell:', 1, true) ~= nil
        or message:find('|Henchant:', 1, true) ~= nil
        or message:find('|Hquest:', 1, true) ~= nil
end

local function isAccessibleString(value)
    if type(issecretvalue) == 'function' then
        local ok, secret = pcall(issecretvalue, value)
        if not ok or secret then return false end
    end
    if type(canaccessvalue) == 'function' then
        local ok, accessible = pcall(canaccessvalue, value)
        if not ok or not accessible then return false end
    end
    return type(value) == 'string'
end

local function isEnabled()
    local db = OldKraken and OldKraken.DB
    local settings = type(db) == 'table' and db.settings
    return type(settings) == 'table' and settings.localizeItemLinks == true
end

local function getItemInfoFn()
    if type(C_Item) == 'table' and type(C_Item.GetItemInfo) == 'function' then
        return C_Item.GetItemInfo
    end
    if type(GetItemInfo) == 'function' then
        return GetItemInfo
    end
    return nil
end

local function compactQueue(order, head, tail)
    local newTail = 0
    for i = head, tail do
        local v = order[i]
        order[i] = nil
        if v ~= nil then
            newTail = newTail + 1
            order[newTail] = v
        end
    end
    return 1, newTail
end

local function cachePut(key, name)
    if cache[key] ~= nil then
        cache[key] = name
        return
    end
    if cacheCount >= MAX_CACHE then
        local oldest = cacheOrder[cacheHead]
        cacheOrder[cacheHead] = nil
        cacheHead = cacheHead + 1
        if oldest ~= nil and cache[oldest] ~= nil then
            cache[oldest] = nil
            cacheCount = cacheCount - 1
        end
        if cacheCount == 0 then
            cacheHead = 1
            cacheTail = 0
        elseif cacheHead > MAX_CACHE * 4 then
            cacheHead, cacheTail = compactQueue(cacheOrder, cacheHead, cacheTail)
        end
    end
    cache[key] = name
    cacheTail = cacheTail + 1
    cacheOrder[cacheTail] = key
    cacheCount = cacheCount + 1
end

local function compactTokenQueue(items, orderId, orderTs, orderSeq, head, tail)
    local newTail = 0
    for i = head, tail do
        local id = orderId[i]
        local ts = orderTs[i]
        local seq = orderSeq[i]
        orderId[i] = nil
        orderTs[i] = nil
        orderSeq[i] = nil
        if id ~= nil and items[id] == seq then
            newTail = newTail + 1
            orderId[newTail] = id
            orderTs[newTail] = ts
            orderSeq[newTail] = seq
        end
    end
    return 1, newTail
end

local function purgeTokenQueue(items, orderId, orderTs, orderSeq, head, tail, count, maxCount, ttl, currentTime, onRemove)
    while head <= tail do
        local id = orderId[head]
        local entryTs = orderTs[head]
        local entrySeq = orderSeq[head]
        if id == nil or items[id] ~= entrySeq then
            orderId[head] = nil
            orderTs[head] = nil
            orderSeq[head] = nil
            head = head + 1
        elseif currentTime > 0 and entryTs > 0 and (currentTime - entryTs) >= ttl then
            orderId[head] = nil
            orderTs[head] = nil
            orderSeq[head] = nil
            head = head + 1
            items[id] = nil
            count = count > 0 and (count - 1) or 0
            if onRemove then onRemove(id) end
        else
            break
        end
    end
    if count == 0 then
        head = 1
        tail = 0
    elseif head > maxCount * 4 then
        head, tail = compactTokenQueue(items, orderId, orderTs, orderSeq, head, tail)
    end
    return head, tail, count
end

local function purgeExpiredPending(currentTime)
    pendingHead, pendingTail, pendingCount = purgeTokenQueue(
        pendingItems, pendingOrderId, pendingOrderTs, pendingOrderSeq,
        pendingHead, pendingTail, pendingCount, MAX_PENDING, PENDING_TTL, currentTime
    )
end

local function clearPending(id)
    if pendingItems[id] == nil then return end
    pendingItems[id] = nil
    pendingCount = pendingCount > 0 and (pendingCount - 1) or 0
end

local function requestAsyncLoad(kind, id, pendingKey)
    local reqFn
    if kind == 'item' then
        reqFn = type(C_Item) == 'table' and type(C_Item.RequestLoadItemDataByID) == 'function' and C_Item.RequestLoadItemDataByID or nil
    elseif kind == 'quest' then
        reqFn = type(C_QuestLog) == 'table' and type(C_QuestLog.RequestLoadQuestByID) == 'function' and C_QuestLog.RequestLoadQuestByID or nil
    end
    if not reqFn then return false end
    local currentTime = now()
    purgeExpiredPending(currentTime)
    if pendingItems[pendingKey] ~= nil then return true end
    if pendingCount >= MAX_PENDING then return false end
    pendingSeq = pendingSeq + 1
    local seq = pendingSeq
    pendingItems[pendingKey] = seq
    pendingTail = pendingTail + 1
    pendingOrderId[pendingTail] = pendingKey
    pendingOrderTs[pendingTail] = currentTime
    pendingOrderSeq[pendingTail] = seq
    pendingCount = pendingCount + 1
    local ok = pcall(reqFn, id)
    if not ok then
        clearPending(pendingKey)
        return false
    end
    return true
end

local function onLateRemove(data)
    local id = lateItemIds[data]
    if id ~= nil then
        lateItemIds[data] = nil
        local byId = lateById[id]
        if byId then
            byId[data] = nil
            if next(byId) == nil then
                lateById[id] = nil
            end
        end
    end
end

local function purgeExpiredLate(currentTime)
    lateHead, lateTail, lateCount = purgeTokenQueue(
        lateItems, lateOrderId, lateOrderTs, lateOrderSeq,
        lateHead, lateTail, lateCount, MAX_LATE, LATE_TTL, currentTime, onLateRemove
    )
end

local function clearLate(data)
    if lateItems[data] == nil then return end
    lateItems[data] = nil
    lateCount = lateCount > 0 and (lateCount - 1) or 0
    onLateRemove(data)
end

local function clearLateById(id)
    local byId = lateById[id]
    if not byId then return end
    local list = {}
    for data in pairs(byId) do
        list[#list + 1] = data
    end
    for _, data in ipairs(list) do
        clearLate(data)
    end
end

local function markLate(id, data)
    local currentTime = now()
    purgeExpiredLate(currentTime)
    if lateItems[data] ~= nil or lateCount >= MAX_LATE then return false end
    lateSeq = lateSeq + 1
    local seq = lateSeq
    lateItems[data] = seq
    lateItemIds[data] = id
    local byId = lateById[id]
    if not byId then
        byId = {}
        lateById[id] = byId
    end
    byId[data] = true
    lateTail = lateTail + 1
    lateOrderId[lateTail] = data
    lateOrderTs[lateTail] = currentTime
    lateOrderSeq[lateTail] = seq
    lateCount = lateCount + 1
    return true
end

local function parseItemPayload(data)
    if not isAccessibleString(data) or data == '' then return nil, nil end
    local _, colonCount = data:gsub(':', ':')
    if colonCount < 7 then return nil, nil end
    if not data:match('^[%w:%-]+$') then return nil, nil end
    local fieldIndex = 0
    local id = nil
    local f7 = 0
    for part in (data .. ':'):gmatch('([^:]*):') do
        fieldIndex = fieldIndex + 1
        if fieldIndex <= 8 and part ~= '' and not part:match('^%-?%d+$') then
            return nil, nil
        end
        if fieldIndex == 1 then
            id = tonumber(part)
            if not id or id <= 0 or id % 1 ~= 0 then
                return nil, nil
            end
        elseif fieldIndex == 7 then
            f7 = tonumber(part) or 0
        elseif fieldIndex >= 8 then
            break
        end
    end
    return id, f7
end

local function parseSimpleId(data)
    if not isAccessibleString(data) or data == '' then return nil end
    local idStr = data:match('^(%d+)$') or data:match('^(%d+):')
    local id = idStr and tonumber(idStr)
    if not id or id <= 0 or id % 1 ~= 0 then return nil end
    return id
end

local function extractLinkDisplayName(link, parseFn)
    if not isAccessibleString(link) then return nil, nil, nil end
    local _, _, linkData, displayName = link:find('|Hitem:([^|]*)|h%[(.-)%]|h')
    if not isAccessibleString(displayName) or displayName == '' then
        return nil, nil, nil
    end
    local linkId, linkF7 = parseFn(linkData)
    if not linkId then
        return nil, nil, nil
    end
    return displayName, linkId, linkF7
end

local function resolveItemName(id, data, f7, cacheKey, pendingKey, noRequest, oldName)
    local fn = getItemInfoFn()
    if not fn then return nil, false end
    local ok, name, itemLink = pcall(fn, 'item:' .. data)
    local resolvedName = nil
    local linkId, linkF7 = nil, nil
    if ok then
        if isAccessibleString(name) and name ~= '' then
            resolvedName = name
        end
        if itemLink ~= nil then
            local linkName
            linkName, linkId, linkF7 = extractLinkDisplayName(itemLink, parseItemPayload)
            if not resolvedName and linkName then
                resolvedName = linkName
            end
        end
    end
    if resolvedName then
        if oldName and oldName:sub(1, #resolvedName + 1) == resolvedName .. ' ' then
            return nil, false
        end
        if f7 and f7 ~= 0 then
            if linkId ~= nil and (linkId ~= id or linkF7 ~= f7) then
                return nil, false
            end
            local baseOk, baseName, baseLink = pcall(fn, id)
            if baseOk then
                local resolvedBase = isAccessibleString(baseName) and baseName ~= '' and baseName or nil
                if not resolvedBase and baseLink ~= nil then
                    resolvedBase = extractLinkDisplayName(baseLink, parseItemPayload)
                end
                if resolvedBase and resolvedName == resolvedBase then
                    return nil, false
                end
            end
        end
        return resolvedName, false
    end
    if not noRequest and requestAsyncLoad('item', id, pendingKey) then
        markLate(pendingKey, cacheKey)
        return nil, true
    end
    return nil, false
end

local function resolveSpellName(id)
    if type(C_Spell) ~= 'table' or type(C_Spell.GetSpellLink) ~= 'function' then
        return nil, false
    end
    local ok, link = pcall(C_Spell.GetSpellLink, id)
    if not ok or not isAccessibleString(link) or link == '' then
        return nil, false
    end
    local _, _, displayName = link:find('|Hspell:[^|]*|h%[(.-)%]|h')
    if not isAccessibleString(displayName) or displayName == '' then
        return nil, false
    end
    return displayName, false
end

local function resolveEnchantName(id)
    if type(C_TradeSkillUI) ~= 'table' or type(C_TradeSkillUI.GetRecipeLink) ~= 'function' then
        return nil, false
    end
    local ok, link = pcall(C_TradeSkillUI.GetRecipeLink, id)
    if not ok or not isAccessibleString(link) or link == '' then
        return nil, false
    end
    local _, _, displayName = link:find('|Henchant:[^|]*|h%[(.-)%]|h')
    if not isAccessibleString(displayName) or displayName == '' then
        return nil, false
    end
    return displayName, false
end

local function resolveQuestName(id, cacheKey, pendingKey, noRequest)
    if type(C_QuestLog) ~= 'table' or type(C_QuestLog.GetTitleForQuestID) ~= 'function' then
        return nil, false
    end
    local ok, title = pcall(C_QuestLog.GetTitleForQuestID, id)
    if ok and isAccessibleString(title) and title ~= '' then
        return title, false
    end
    if not noRequest and requestAsyncLoad('quest', id, pendingKey) then
        markLate(pendingKey, cacheKey)
        return nil, true
    end
    return nil, false
end

local function resolveByKind(kind, id, data, f7, cacheKey, pendingKey, noRequest, oldName)
    if kind == 'item' then
        return resolveItemName(id, data, f7, cacheKey, pendingKey, noRequest, oldName)
    elseif kind == 'spell' then
        return resolveSpellName(id)
    elseif kind == 'enchant' then
        return resolveEnchantName(id)
    elseif kind == 'quest' then
        return resolveQuestName(id, cacheKey, pendingKey, noRequest)
    end
    return nil, false
end

function Module:LocalizeMessage(message, noRequest)
    if not isAccessibleString(message) or not hasSupportedLink(message) then
        return nil, nil
    end
    local seen = {}
    local unresolved = nil
    local changed = false
    local out = message:gsub('(|H(%a+):([^|]*)|h)([%[%(])(.-)([%]%)])(|h)', function(prefix, kind, data, openBr, oldName, closeBr, tail)
        if not ((openBr == '[' and closeBr == ']') or (openBr == '(' and closeBr == ')')) then return nil end
        if not SUPPORTED_KINDS[kind] or not isAccessibleString(oldName) then return nil end
        local head = prefix .. openBr
        local fullTail = closeBr .. tail
        local id, f7
        if kind == 'item' then
            id, f7 = parseItemPayload(data)
        else
            id = parseSimpleId(data)
        end
        if not id then return nil end
        local cacheKey = kind .. ':' .. data
        local pendingKey = kind .. ':' .. id
        local name = seen[cacheKey]
        if name == nil then
            name = cache[cacheKey]
            if name == nil then
                local isPending
                name, isPending = resolveByKind(kind, id, data, f7, cacheKey, pendingKey, noRequest, oldName)
                if name then
                    cachePut(cacheKey, name)
                else
                    seen[cacheKey] = false
                    if isPending then
                        unresolved = unresolved or {}
                        unresolved[cacheKey] = pendingKey
                    end
                    return nil
                end
            end
            seen[cacheKey] = name
        elseif name == false then
            return nil
        end
        if kind == 'item' and oldName:sub(1, #name + 1) == name .. ' ' then return nil end
        if name == oldName then return nil end
        changed = true
        return head .. name .. fullTail
    end)
    return changed and out or nil, unresolved
end

local function isAddonLoaded(addonName)
    local isLoaded = type(C_AddOns) == 'table' and C_AddOns.IsAddOnLoaded
    if type(isLoaded) ~= 'function' then isLoaded = IsAddOnLoaded end
    if type(isLoaded) ~= 'function' then return true, false end
    local ok, loaded = pcall(isLoaded, addonName)
    return ok, loaded and true or false
end

local function isForbiddenFrame(frame)
    if type(frame) ~= 'table' or type(frame.IsForbidden) ~= 'function' then
        return false
    end
    local ok, forbidden = pcall(frame.IsForbidden, frame)
    return not ok or forbidden == true
end

local function isUnnamedFrame(frame)
    if type(frame.GetName) ~= 'function' then return true end
    local ok, name = pcall(frame.GetName, frame)
    return ok and name == nil
end

local function transformEllesmereWindows(has, fix)
    local okLoaded, loaded = isAddonLoaded('EllesmereUIChat')
    if not okLoaded or not loaded then return end
    if type(UIParent) ~= 'table' or type(UIParent.GetChildren) ~= 'function' then return end
    local containers = { pcall(UIParent.GetChildren, UIParent) }
    if containers[1] ~= true then return end
    for i = 2, #containers do
        local container = containers[i]
        if type(container) == 'table' and not isForbiddenFrame(container) and isUnnamedFrame(container)
            and type(container.GetChildren) == 'function' then
            local children = { pcall(container.GetChildren, container) }
            if children[1] == true then
                for j = 2, #children do
                    local child = children[j]
                    if type(child) == 'table' and not isForbiddenFrame(child) and isUnnamedFrame(child)
                        and type(child.TransformMessages) == 'function' then
                        local okType, isSmf = true, true
                        if type(child.IsObjectType) == 'function' then
                            okType, isSmf = pcall(child.IsObjectType, child, 'ScrollingMessageFrame')
                        end
                        if okType and isSmf then
                            pcall(child.TransformMessages, child, has, fix)
                        end
                    end
                end
            end
        end
    end
end

local function fixShown()
    lateTimer = false
    if not isEnabled() or (lateCount == 0 and readyFixCount == 0) then return end
    local donePayloads = {}
    local doneSet = {}
    if readyFixCount > 0 then
        for cacheKey in pairs(readyFixes) do
            doneSet[cacheKey] = true
        end
        readyFixes = {}
        readyFixCount = 0
    end
    if lateCount > 0 then
        purgeExpiredLate(now())
        for cacheKey in pairs(lateItems) do
            local pendingKey = lateItemIds[cacheKey]
            local kind, data = cacheKey:match('^([^:]+):(.*)$')
            local id = pendingKey and tonumber(pendingKey:match(':(%d+)$'))
            local f7 = nil
            if kind == 'item' then
                local _, parsedF7 = parseItemPayload(data)
                f7 = parsedF7
            end
            local name = cache[cacheKey] or (id and resolveByKind(kind, id, data, f7, cacheKey, pendingKey, true))
            if name then
                cachePut(cacheKey, name)
                donePayloads[#donePayloads + 1] = cacheKey
                doneSet[cacheKey] = true
            end
        end
        for _, cacheKey in ipairs(donePayloads) do
            clearLate(cacheKey)
        end
    end
    if next(doneSet) == nil then return end

    local function has(entryOrMsg)
        local msg = type(entryOrMsg) == 'table' and entryOrMsg.message or entryOrMsg
        if not isAccessibleString(msg) then return false end
        if not hasSupportedLink(msg) then return false end
        for linkKind, linkData in msg:gmatch('|H(%a+):([^|]*)|h') do
            if doneSet[linkKind .. ':' .. linkData] then return true end
        end
        return false
    end

    local function fix(entryOrMsg, ...)
        if type(entryOrMsg) == 'table' then
            if not isAccessibleString(entryOrMsg.message) then return end
            local localized = Module:LocalizeMessage(entryOrMsg.message, true)
            if localized then
                entryOrMsg.message = localized
            end
            return
        end
        if not isAccessibleString(entryOrMsg) then return entryOrMsg, ... end
        local localized = Module:LocalizeMessage(entryOrMsg, true)
        if localized then
            return localized, ...
        end
        return entryOrMsg, ...
    end

    local numWindows = tonumber(NUM_CHAT_WINDOWS) or 10
    for i = 1, numWindows do
        local chatFrame = _G and _G['ChatFrame' .. i]
        if type(chatFrame) == 'table' and type(chatFrame.TransformMessages) == 'function' then
            pcall(chatFrame.TransformMessages, chatFrame, has, fix)
        end
    end
    transformEllesmereWindows(has, fix)
end

local function scheduleFix(delay)
    if lateTimer or (lateCount == 0 and readyFixCount == 0) then return end
    if type(C_Timer) ~= 'table' or type(C_Timer.After) ~= 'function' then return end
    lateTimer = true
    local wait = delay ~= nil and delay or (readyFixCount > 0 and 0 or 0.25)
    C_Timer.After(wait, fixShown)
end

local function removeChatWaitData(data)
    chatWaits[data] = nil
    local id = chatWaitIds[data]
    if id ~= nil then
        chatWaitIds[data] = nil
        local byId = chatWaitById[id]
        if byId then
            byId[data] = nil
            if next(byId) == nil then
                chatWaitById[id] = nil
            end
        end
    end
end

local function clearChatWaits()
    chatWaits = {}
    chatWaitIds = {}
    chatWaitById = {}
    chatWaitCount = 0
end

local function purgeChatWaits(currentTime)
    for data, messages in pairs(chatWaits) do
        for messageID, timestamp in pairs(messages) do
            if currentTime >= timestamp and currentTime - timestamp >= CHAT_WAIT_TTL then
                messages[messageID] = nil
                chatWaitCount = chatWaitCount - 1
            end
        end
        if next(messages) == nil then removeChatWaitData(data) end
    end
end

local function addChatWaits(messageID, unresolved)
    if not isAccessibleString(messageID) or messageID == '' or type(unresolved) ~= 'table' then return end
    local currentTime = now()
    purgeChatWaits(currentTime)
    for data, id in pairs(unresolved) do
        local messages = chatWaits[data]
        if not messages or not messages[messageID] then
            -- Dropping new associations at capacity is safe: display stays original.
            if chatWaitCount >= MAX_CHAT_WAITS then return end
            if not messages then
                messages = {}
                chatWaits[data] = messages
                chatWaitIds[data] = id
                local byId = chatWaitById[id]
                if not byId then
                    byId = {}
                    chatWaitById[id] = byId
                end
                byId[data] = true
            end
            messages[messageID] = currentTime
            chatWaitCount = chatWaitCount + 1
        end
    end
end

local function pruneChatMessage(messageID, unresolved)
    for data, messages in pairs(chatWaits) do
        if messages[messageID] ~= nil and (not unresolved or not unresolved[data]) then
            messages[messageID] = nil
            chatWaitCount = chatWaitCount - 1
            if next(messages) == nil then removeChatWaitData(data) end
        end
    end
end

local function chattyModifierImpl(data)
    if not isEnabled() then clearChatWaits(); return end
    if type(data) ~= 'table' then return end
    local text, id = data.text, data.id
    if not isAccessibleString(text) or not isAccessibleString(id) or id == '' then return end
    if not text:find('|H', 1, true) or not hasSupportedLink(text) then return end
    local localized, unresolved = Module:LocalizeMessage(text)
    pruneChatMessage(id, unresolved)
    addChatWaits(id, unresolved)
    if localized then data.text = localized end
end

local function chattyModifier(data)
    -- Chattynator removes modifiers that raise errors, so fail closed here.
    pcall(chattyModifierImpl, data)
end

local function registerChattyModifier()
    if modifierRegistered then return end
    local api = type(Chattynator) == 'table' and Chattynator.API
    if type(api) ~= 'table' or type(api.AddModifier) ~= 'function'
        or type(api.InvalidateMessage) ~= 'function' then return end
    -- Even a throwing registration may have installed a wrapper: never retry it.
    modifierRegistered = true
    pcall(api.AddModifier, chattyModifier)
end

local function invalidateChatWaits(pendingKey, success)
    purgeChatWaits(now())
    local byId = chatWaitById[pendingKey]
    if not byId then return end
    local id = tonumber(pendingKey:match(':(%d+)$'))
    local payloads = {}
    for cacheKey in pairs(byId) do
        payloads[#payloads + 1] = cacheKey
    end
    local toInvalidate = {}
    local api = type(Chattynator) == 'table' and Chattynator.API
    local canInvalidate = success ~= false and type(api) == 'table' and type(api.InvalidateMessage) == 'function'
    for _, cacheKey in ipairs(payloads) do
        local messages = chatWaits[cacheKey]
        if messages then
            if success ~= false then
                local kind, data = cacheKey:match('^([^:]+):(.*)$')
                local f7 = nil
                if kind == 'item' then
                    local _, parsedF7 = parseItemPayload(data)
                    f7 = parsedF7
                end
                local name = cache[cacheKey] or (id and resolveByKind(kind, id, data, f7, cacheKey, pendingKey, true))
                if name then
                    cachePut(cacheKey, name)
                    removeChatWaitData(cacheKey)
                    for messageID in pairs(messages) do
                        chatWaitCount = chatWaitCount - 1
                        if canInvalidate then
                            toInvalidate[messageID] = true
                        end
                    end
                end
            else
                removeChatWaitData(cacheKey)
                for _ in pairs(messages) do
                    chatWaitCount = chatWaitCount - 1
                end
            end
        end
    end
    -- Release the entire batch before invalidation, which may render immediately.
    for messageID in pairs(toInvalidate) do
        pcall(api.InvalidateMessage, messageID)
    end
end

local function chattynatorMayBeActive()
    -- The public modifier API exposes no identity for the frame invoking a
    -- filter. Protect the backing store even if the API is not ready yet.
    if Chattynator ~= nil then return true end
    local ok, loaded = isAddonLoaded('Chattynator')
    return not ok or loaded
end

local function ellesmereMayBeActive()
    if EllesmereUIChat ~= nil then return true end
    local ok, loaded = isAddonLoaded('EllesmereUIChat')
    return ok and loaded
end

local function hasSecretArg(...)
    if type(issecretvalue) ~= 'function' then return false end
    local n = select('#', ...)
    for i = 1, n do
        local v = select(i, ...)
        if v ~= nil then
            local ok, secret = pcall(issecretvalue, v)
            if not ok or secret then return true end
        end
    end
    return false
end

local function queueReadyFixes(message)
    for linkKind, linkData in message:gmatch('|H(%a+):([^|]*)|h') do
        if SUPPORTED_KINDS[linkKind] then
            local cacheKey = linkKind .. ':' .. linkData
            if not readyFixes[cacheKey] then
                if readyFixCount >= MAX_LATE then return end
                readyFixes[cacheKey] = true
                readyFixCount = readyFixCount + 1
            end
        end
    end
end

local function filterChat(chatFrame, event, message, ...)
    if not isEnabled() then clearChatWaits(); return false end
    if not isAccessibleString(message) or not hasSupportedLink(message) then return false end
    if chattynatorMayBeActive() then return false end
    if hasSecretArg(...) then return false end
    local localized = Module:LocalizeMessage(message)
    if localized then
        if ellesmereMayBeActive() and type(C_Timer) == 'table' and type(C_Timer.After) == 'function' then
            queueReadyFixes(message)
            scheduleFix(0)
            return false
        end
        return false, localized, ...
    end
    return false
end

local registeredEvents = {}
local function registerFilter()
    local modern = type(ChatFrameUtil) == 'table' and ChatFrameUtil.AddMessageEventFilter
    local legacy = type(ChatFrame_AddMessageEventFilter) == 'function' and ChatFrame_AddMessageEventFilter or nil
    for _, event in ipairs(CHAT_EVENTS) do
        if not registeredEvents[event] then
            local ok = false
            if type(modern) == 'function' then
                ok = pcall(modern, event, filterChat)
            end
            if not ok and legacy then
                ok = pcall(legacy, event, filterChat)
            end
            if ok then
                registeredEvents[event] = true
            end
        end
    end
end

registerFilter()
registerChattyModifier()

local frame = CreateFrame('Frame')
frame:RegisterEvent('PLAYER_LOGIN')
pcall(frame.RegisterEvent, frame, 'ADDON_LOADED')
pcall(frame.RegisterEvent, frame, 'GET_ITEM_INFO_RECEIVED')
pcall(frame.RegisterEvent, frame, 'ITEM_DATA_LOAD_RESULT')
pcall(frame.RegisterEvent, frame, 'QUEST_DATA_LOAD_RESULT')
frame:SetScript('OnEvent', function(_, event, id, success)
    local t0 = OldKraken and OldKraken.perfEnabled and type(debugprofilestop) == 'function' and debugprofilestop() or nil
    if event == 'PLAYER_LOGIN' or event == 'ADDON_LOADED' then
        registerFilter()
        registerChattyModifier()
    elseif event == 'GET_ITEM_INFO_RECEIVED' or event == 'ITEM_DATA_LOAD_RESULT' or event == 'QUEST_DATA_LOAD_RESULT' then
        local pendingKey = id ~= nil and ((event == 'QUEST_DATA_LOAD_RESULT' and 'quest:' or 'item:') .. tostring(id)) or nil
        if pendingKey then
            clearPending(pendingKey)
            if isEnabled() then
                invalidateChatWaits(pendingKey, success)
            else
                clearChatWaits()
            end
            if success == false then
                clearLateById(pendingKey)
            elseif lateById[pendingKey] ~= nil and isEnabled() then
                scheduleFix()
            end
        end
    end
    if t0 and OldKraken.PerfRecord then OldKraken:PerfRecord('itemlocale.event', debugprofilestop() - t0) end
end)
