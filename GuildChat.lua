OldKraken = OldKraken or {}

local GuildChat = {}
OldKraken.GuildChat = GuildChat

local T = OldKraken.Translate or function(s) return s end
local UIStyle = OldKraken.UIStyle

local RETENTION_SECONDS = 7 * 86400
local MAX_ENTRIES = 2000
local BATCH_TRIM = 100

BINDING_HEADER_OLDKRAKEN = 'Old Kraken'
BINDING_NAME_OLDKRAKEN_TOGGLE_CHAT = T('Відкрити Чат гільдії')
BINDING_NAME_OLDKRAKEN_TOGGLE_HUB = T('Відкрити вікно Old Kraken')

local function serverTime()
    if type(GetServerTime) == 'function' then
        local ok, ts = pcall(GetServerTime)
        if ok and type(ts) == 'number' and ts > 0 then return ts end
    end
    if type(time) == 'function' then
        local ok, ts = pcall(time)
        if ok and type(ts) == 'number' and ts > 0 then return ts end
    end
    return 0
end

local function isAccessibleValue(value)
    if type(issecretvalue) == 'function' then
        local ok, secret = pcall(issecretvalue, value)
        if not ok or secret then return false end
    end
    if type(canaccessvalue) == 'function' then
        local ok, accessible = pcall(canaccessvalue, value)
        if not ok or not accessible then return false end
    end
    return true
end

local function isUsableString(value)
    return isAccessibleValue(value) and type(value) == 'string' and value ~= ''
end

local function isValidLevel(value)
    return isAccessibleValue(value) and type(value) == 'number' and value >= 1 and value <= 60 and math.floor(value) == value
end

local function shortName(name)
    if not isUsableString(name) then return '' end
    return string.match(name, '^([^%-]+)') or name
end

local CYR_LOWER = {
    ['А'] = 'а', ['Б'] = 'б', ['В'] = 'в', ['Г'] = 'г', ['Ґ'] = 'ґ', ['Д'] = 'д',
    ['Е'] = 'е', ['Є'] = 'є', ['Ж'] = 'ж', ['З'] = 'з', ['И'] = 'и', ['І'] = 'і',
    ['Ї'] = 'ї', ['Й'] = 'й', ['К'] = 'к', ['Л'] = 'л', ['М'] = 'м', ['Н'] = 'н',
    ['О'] = 'о', ['П'] = 'п', ['Р'] = 'р', ['С'] = 'с', ['Т'] = 'т', ['У'] = 'у',
    ['Ф'] = 'ф', ['Х'] = 'х', ['Ц'] = 'ц', ['Ч'] = 'ч', ['Ш'] = 'ш', ['Щ'] = 'щ',
    ['Ь'] = 'ь', ['Ю'] = 'ю', ['Я'] = 'я', ['Ё'] = 'ё', ['Ъ'] = 'ъ', ['Ы'] = 'ы',
    ['Э'] = 'э',
}

local function utf8Lower(text)
    if not isUsableString(text) then return '' end
    local lowered = string.lower(text)
    return (string.gsub(lowered, '[\208\209\210][\128-\191]', CYR_LOWER))
end

local function stripWowFormatting(text)
    if not isUsableString(text) then return '' end
    local clean = string.gsub(text, '|c%x%x%x%x%x%x%x%x', '')
    clean = string.gsub(clean, '|r', '')
    clean = string.gsub(clean, '|H[^|]*|h(.-)|h', '%1')
    clean = string.gsub(clean, '|T[^|]*|t', '')
    return clean
end

local function stripWowFormattingForMention(text)
    if not isUsableString(text) then return '' end
    local clean = string.gsub(text, '|H[^|]*|h.-|h', ' ')
    clean = string.gsub(clean, '|c%x%x%x%x%x%x%x%x', '')
    clean = string.gsub(clean, '|r', '')
    clean = string.gsub(clean, '|T[^|]*|t', '')
    return clean
end

local pendingItemIds = nil
local itemRefreshPending = false

local function isItemCached(id)
    local fn = (type(C_Item) == 'table' and type(C_Item.GetItemInfo) == 'function' and C_Item.GetItemInfo)
        or (type(GetItemInfo) == 'function' and GetItemInfo)
    if not fn then return false end
    local ok, name = pcall(fn, id)
    if not ok then return false end
    return isUsableString(name)
end

local function isQuestCached(id)
    if type(C_QuestLog) ~= 'table' or type(C_QuestLog.GetTitleForQuestID) ~= 'function' then
        return false
    end
    local ok, title = pcall(C_QuestLog.GetTitleForQuestID, id)
    if not ok then return false end
    return isUsableString(title)
end

local function hasSupportedLink(text)
    return string.find(text, '|Hitem:', 1, true) ~= nil
        or string.find(text, '|Hspell:', 1, true) ~= nil
        or string.find(text, '|Henchant:', 1, true) ~= nil
        or string.find(text, '|Hquest:', 1, true) ~= nil
end

local function isItemLinkLocalizationEnabled()
    local db = OldKraken and OldKraken.DB
    local settings = type(db) == 'table' and db.settings
    return type(settings) == 'table' and settings.localizeItemLinks == true
end

local function localizeLinks(text, trackPending)
    if not isUsableString(text) then return '' end
    if not isItemLinkLocalizationEnabled() then return text end
    local loc = OldKraken.ItemLinkLocale
    if loc and type(loc.LocalizeMessage) == 'function' and hasSupportedLink(text) then
        local out, unresolved = loc:LocalizeMessage(text, true)
        if trackPending then
            if type(unresolved) == 'table' then
                pendingItemIds = pendingItemIds or {}
                for _, pendingKey in pairs(unresolved) do
                    pendingItemIds[pendingKey] = true
                end
            else
                local target = out or text
                for itemIdStr in string.gmatch(target, '|Hitem:(%d+)') do
                    local id = tonumber(itemIdStr)
                    if id and not isItemCached(id) then
                        pendingItemIds = pendingItemIds or {}
                        pendingItemIds['item:' .. id] = true
                    end
                end
                for questIdStr in string.gmatch(target, '|Hquest:(%d+)') do
                    local id = tonumber(questIdStr)
                    if id and not isQuestCached(id) then
                        pendingItemIds = pendingItemIds or {}
                        pendingItemIds['quest:' .. id] = true
                    end
                end
            end
        end
        if isUsableString(out) then return out end
    end
    return text
end

local function currentScopeKey()
    local db = OldKraken.DB
    if type(db) ~= 'table' or type(GetGuildInfo) ~= 'function' then return nil end
    local guild = GetGuildInfo('player')
    if not isUsableString(guild) then return nil end
    local realm = OldKraken.Database and OldKraken.Database.GetRealmScope and OldKraken.Database:GetRealmScope() or 'Forever'
    if not isUsableString(realm) then return nil end
    return realm .. '\001' .. guild
end

local classCache, levelCache, rosterNamesCache, lastCacheScope = {}, {}, nil, nil

local function ensureScopeBucket(createIfMissing)
    local key = currentScopeKey()
    if key ~= lastCacheScope then
        classCache, levelCache, rosterNamesCache, lastCacheScope = {}, {}, nil, key
    end
    local db = OldKraken.DB
    if not key or type(db) ~= 'table' then return nil, nil end
    if type(db.guildChat) ~= 'table' then
        if not createIfMissing then return nil, key end
        db.guildChat = {}
    end
    if type(db.guildChat.guilds) ~= 'table' then
        if not createIfMissing then return nil, key end
        db.guildChat.guilds = {}
    end
    local bucket = db.guildChat.guilds[key]
    if type(bucket) ~= 'table' then
        if not createIfMissing then return nil, key end
        bucket = {entries = {}}
        db.guildChat.guilds[key] = bucket
    elseif type(bucket.entries) ~= 'table' then
        bucket.entries = {}
    end
    return bucket, key
end

local function pruneEntries(entries, now)
    if type(entries) ~= 'table' or #entries == 0 then return 0 end
    local cutoff = (type(now) == 'number' and now > RETENTION_SECONDS) and (now - RETENTION_SECONDS) or 0
    local drop = 0
    local count = #entries
    while drop < count do
        local entry = entries[drop + 1]
        local ts = type(entry) == 'table' and tonumber(entry.t) or 0
        if cutoff > 0 and ts > 0 and ts < cutoff then
            drop = drop + 1
        else
            break
        end
    end
    if count - drop > MAX_ENTRIES then
        drop = count - (MAX_ENTRIES - BATCH_TRIM)
    end
    if drop == 0 then return 0 end
    for i = 1, count - drop do
        entries[i] = entries[i + drop]
    end
    for i = count - drop + 1, count do
        entries[i] = nil
    end
    return drop
end

local function scanRosterCache(author)
    if type(GetNumGuildMembers) == 'function' and type(GetGuildRosterInfo) == 'function' then
        rosterNamesCache = {}
        local total = GetNumGuildMembers() or 0
        for i = 1, total do
            local name, _, _, level, _, _, _, _, _, _, classFileName = GetGuildRosterInfo(i)
            local short = name and shortName(name) or ''
            if isUsableString(short) then
                rosterNamesCache[utf8Lower(short)] = true
                if isUsableString(classFileName) then
                    classCache[short] = classFileName
                end
                if isValidLevel(level) then
                    levelCache[short] = level
                end
            end
        end
        if isUsableString(author) then
            if classCache[author] == nil then classCache[author] = false end
            if levelCache[author] == nil then levelCache[author] = false end
        end
    end
end

local function getRosterNamesCache()
    if rosterNamesCache ~= nil then return rosterNamesCache end
    scanRosterCache(nil)
    return rosterNamesCache or {}
end

local function resolveClassFile(guid, author)
    if isUsableString(guid) and type(GetPlayerInfoByGUID) == 'function' then
        local ok, _, classFile = pcall(GetPlayerInfoByGUID, guid)
        if ok and isUsableString(classFile) then
            if isUsableString(author) then classCache[author] = classFile end
            return classFile
        end
    end
    if isUsableString(author) and classCache[author] ~= nil then
        return classCache[author] or nil
    end
    scanRosterCache(author)
    if isUsableString(author) and classCache[author] ~= nil then
        return classCache[author] or nil
    end
    return nil
end

local function resolveLevel(author)
    if not isUsableString(author) then return nil end
    if levelCache[author] ~= nil then
        return levelCache[author] or nil
    end
    scanRosterCache(author)
    if levelCache[author] ~= nil then
        return levelCache[author] or nil
    end
    return nil
end

local function classHex(classFile)
    local colors = RAID_CLASS_COLORS
    local c = classFile and type(colors) == 'table' and colors[classFile]
    if type(c) ~= 'table' or not c.r or not c.g or not c.b then
        return 'e6ebf2'
    end
    return string.format('%02x%02x%02x', math.floor(c.r * 255 + 0.5), math.floor(c.g * 255 + 0.5), math.floor(c.b * 255 + 0.5))
end

local function dayKeyFor(ts)
    if type(date) ~= 'function' or type(ts) ~= 'number' or ts <= 0 then return '' end
    return date('%Y-%m-%d', ts)
end

local function dayLabelFor(ts, todayKey, yesterdayKey)
    if type(date) ~= 'function' or type(ts) ~= 'number' or ts <= 0 then return '' end
    local key = date('%Y-%m-%d', ts)
    local dmy = date('%d.%m.%Y', ts)
    if key == todayKey then return T('Сьогодні') .. ' · ' .. dmy end
    if key == yesterdayKey then return T('Вчора') .. ' · ' .. dmy end
    return dmy
end

local function timeLabelFor(ts)
    if type(date) ~= 'function' or type(ts) ~= 'number' or ts <= 0 then return '--:--' end
    return date('%H:%M', ts)
end

local pageState = {
    frame = nil,
    dirty = true,
    copyDialog = nil,
    ctxMenu = nil,
    ctxAuthor = nil,
    lastDayKey = '',
    hadEmptyPlaceholder = false,
    visibleCount = 0,
    lastVisible = nil,
}

function GuildChat:RecordMessage(text, sender, guid, timestamp)
    if not isUsableString(text) then return false end
    local author = shortName(sender)
    if author == '' then return false end
    local bucket = ensureScopeBucket(true)
    if not bucket then return false end
    local now = tonumber(timestamp) or serverTime()
    local entries = bucket.entries
    local entry = {
        t = now,
        a = author,
        m = text,
        c = resolveClassFile(guid, author),
        l = resolveLevel(author),
    }
    entries[#entries + 1] = entry
    local dropped = pruneEntries(entries, now)
    self:OnMessageAdded(entry, dropped > 0)
    return true
end

function GuildChat:GetEntries(filterText)
    local bucket = ensureScopeBucket(false)
    if not bucket then return {}, 0 end
    local entries = bucket.entries
    local dropped = pruneEntries(entries, serverTime())
    if dropped > 0 and pageState.frame then
        pageState.dirty = true
    end
    local total = #entries
    local q = isUsableString(filterText) and utf8Lower(string.gsub(filterText, '^%s*(.-)%s*$', '%1')) or ''
    if q == '' then
        return entries, total
    end
    local filtered = {}
    for i = 1, total do
        local e = entries[i]
        if type(e) == 'table' then
            local haystack = utf8Lower((e.a or '') .. ' ' .. stripWowFormatting(localizeLinks(e.m or '')))
            if string.find(haystack, q, 1, true) then
                filtered[#filtered + 1] = e
            end
        end
    end
    return filtered, total
end

function GuildChat:FormatPlainText(entries)
    local list = entries or self:GetEntries()
    if #list == 0 then return '' end
    local lines = {}
    for i = 1, #list do
        local e = list[i]
        local dmy = (type(date) == 'function' and type(e.t) == 'number' and e.t > 0) and date('%d.%m %H:%M', e.t) or '--:--'
        lines[#lines + 1] = string.format('[%s] [%s]: %s', dmy, e.a or '?', stripWowFormatting(localizeLinks(e.m or '')))
    end
    return table.concat(lines, '\n')
end

function GuildChat:ClearHistory()
    local bucket = ensureScopeBucket(false)
    if not bucket then return false end
    bucket.entries = {}
    self:MarkDirty()
    return true
end

local MAX_GUILD_CHAT_BYTES = 255

local function trimUtf8ToBytes(text, maxBytes)
    if type(text) ~= 'string' then return '' end
    if #text <= maxBytes then return text end
    local pos = maxBytes
    while pos > 0 do
        local nextB = string.byte(text, pos + 1)
        if not nextB or nextB < 128 or nextB >= 192 then
            return string.sub(text, 1, pos)
        end
        pos = pos - 1
    end
    return ''
end

function GuildChat:SendMessage(text)
    if type(text) ~= 'string' then return false end
    local trimmed = string.gsub(text, '^%s*(.-)%s*$', '%1')
    if trimmed == '' or #trimmed > MAX_GUILD_CHAT_BYTES then return false end
    local sendFn = (type(SendChatMessage) == 'function' and SendChatMessage)
        or (C_ChatInfo and type(C_ChatInfo.SendChatMessage) == 'function' and C_ChatInfo.SendChatMessage)
    if type(sendFn) ~= 'function' then return false end
    local ok = pcall(sendFn, trimmed, 'GUILD')
    return ok and true or false
end

local chatFrameUtilLinkHooked = false
local chatEditLinkHooked = false

local function isComposeActive()
    local box = pageState.compose
    if not box then return false end
    if type(box.IsVisible) == 'function' and not box:IsVisible() then return false end
    if pageState.frame and type(pageState.frame.IsVisible) == 'function' and not pageState.frame:IsVisible() then return false end
    return type(box.HasFocus) == 'function' and box:HasFocus() and true or false
end

local function insertIntoCompose(text)
    local box = pageState.compose
    if not box or type(text) ~= 'string' or text == '' then return false end
    local current = box:GetText() or ''
    if #current + #text > MAX_GUILD_CHAT_BYTES then
        if pageState.byteCounter then
            pageState.byteCounter:SetText(string.format(T('%d / %d (ліміт)'), #current, MAX_GUILD_CHAT_BYTES))
            if type(pageState.byteCounter.SetTextColor) == 'function' then
                pageState.byteCounter:SetTextColor(0.95, 0.35, 0.35, 1)
            end
        end
        return false
    end
    if type(box.Insert) == 'function' then
        box:Insert(text)
    else
        box:SetText(current .. text)
    end
    if type(pageState.updateByteCounter) == 'function' then
        pageState.updateByteCounter(box:GetText() or '')
    end
    return true
end

local function handleChatInsertLink(text)
    if isComposeActive() and type(text) == 'string' and text ~= '' then
        insertIntoCompose(text)
        return true
    end
    return false
end

local function installChatLinkHook()
    if not chatFrameUtilLinkHooked and type(ChatFrameUtil) == 'table' and type(ChatFrameUtil.InsertLink) == 'function' then
        chatFrameUtilLinkHooked = true
        local orig = ChatFrameUtil.InsertLink
        ChatFrameUtil.InsertLink = function(...)
            local text = select(1, ...)
            if text == ChatFrameUtil then
                text = select(2, ...)
            end
            if handleChatInsertLink(text) then
                return true
            end
            return orig(...)
        end
    end
    if not chatEditLinkHooked and type(ChatEdit_InsertLink) == 'function' then
        chatEditLinkHooked = true
        local orig = ChatEdit_InsertLink
        ChatEdit_InsertLink = function(...)
            local text = select(1, ...)
            if handleChatInsertLink(text) then
                return true
            end
            return orig(...)
        end
    end
end

local function updateOnlineCount()
    if not pageState.onlineLabel then return end
    local total, online = 0, 0
    if type(GetNumGuildMembers) == 'function' then
        local a, b = GetNumGuildMembers()
        total = tonumber(a) or 0
        online = tonumber(b) or 0
        if online == 0 and total > 0 and type(GetGuildRosterInfo) == 'function' then
            for i = 1, total do
                local _, _, _, _, _, _, _, _, isOnline = GetGuildRosterInfo(i)
                if isOnline then online = online + 1 end
            end
        end
    end
    pageState.onlineLabel:SetText(string.format(T('у грі %d з %d'), online, total))
end

local function ensureCopyDialog()
    if pageState.copyDialog then return pageState.copyDialog end
    local d = CreateFrame('Frame', 'OldKrakenGuildChatCopyDialog', UIParent)
    d:SetSize(600, 360)
    d:SetPoint('CENTER')
    d:SetFrameStrata('DIALOG')
    d:EnableMouse(true)
    if d.SetMovable then d:SetMovable(true) end
    if d.RegisterForDrag then d:RegisterForDrag('LeftButton') end
    if d.SetScript then
        d:SetScript('OnDragStart', d.StartMoving)
        d:SetScript('OnDragStop', d.StopMovingOrSizing)
    end
    UIStyle.Window(d)

    local title = UIStyle.Label(d, T('Копіювання історії чату (Ctrl+C)'), 14, 'brandGold')
    title:SetPoint('TOPLEFT', d, 'TOPLEFT', 16, -9)

    local close = CreateFrame('Button', nil, d, 'UIPanelButtonTemplate')
    close:SetSize(22, 22)
    close:SetPoint('TOPRIGHT', d, 'TOPRIGHT', -8, -5)
    close:SetText('X')
    UIStyle.Button(close, 'secondary')
    close:SetScript('OnClick', function() d:Hide() end)

    local scroll = CreateFrame('ScrollFrame', 'OldKrakenGuildChatCopyScroll', d, 'UIPanelScrollFrameTemplate')
    scroll:SetPoint('TOPLEFT', d, 'TOPLEFT', 16, -46)
    scroll:SetPoint('BOTTOMRIGHT', d, 'BOTTOMRIGHT', -36, 40)
    UIStyle.ScrollBar(scroll)

    local edit = CreateFrame('EditBox', nil, scroll)
    edit:SetMultiLine(true)
    edit:SetAutoFocus(false)
    edit:SetFont(UIStyle.FontPath('regular'), 12, '')
    edit:SetWidth(540)
    edit:SetTextColor(0.92, 0.94, 0.97)
    edit:SetScript('OnEscapePressed', function() d:Hide() end)
    scroll:SetScrollChild(edit)

    local hint = UIStyle.Label(d, T('Виділіть або натисніть Ctrl+C, щоб скопіювати текст'), 11, 'mutedText')
    hint:SetPoint('BOTTOMLEFT', d, 'BOTTOMLEFT', 16, 14)

    d.title = title
    d.scroll = scroll
    d.edit = edit
    d:Hide()
    if type(UISpecialFrames) == 'table' then
        local exists = false
        for i = 1, #UISpecialFrames do
            if UISpecialFrames[i] == 'OldKrakenGuildChatCopyDialog' then exists = true; break end
        end
        if not exists then table.insert(UISpecialFrames, 'OldKrakenGuildChatCopyDialog') end
    end
    pageState.copyDialog = d
    return d
end

local function estimateTextHeight(bodyText)
    if type(bodyText) ~= 'string' or bodyText == '' then return 274 end
    local lines = 0
    for line in string.gmatch(bodyText .. '\n', '([^\n]*)\n') do
        lines = lines + math.max(1, math.ceil(#line / 68))
    end
    return math.max(274, lines * 15 + 24)
end

local function showCopyDialog(titleText, bodyText)
    local d = ensureCopyDialog()
    local text = bodyText or ''
    local isSingleLine = not string.find(text, '\n', 1, true) and #text <= 80
    if type(d.SetSize) == 'function' then
        d:SetSize(isSingleLine and 360 or 600, isSingleLine and 120 or 360)
    end
    if type(d.edit.SetWidth) == 'function' then
        d.edit:SetWidth(isSingleLine and 300 or 540)
    end
    d.title:SetText(titleText)
    if d.edit.SetHeight then
        d.edit:SetHeight(isSingleLine and 32 or estimateTextHeight(text))
    end
    d.edit:SetText(text)
    if d.scroll and d.scroll.UpdateScrollChildRect then d.scroll:UpdateScrollChildRect() end
    d:Show()
    if d.edit.SetFocus then d.edit:SetFocus() end
    if d.edit.HighlightText then d.edit:HighlightText() end
end

local function openAuthorMenu(author)
    if type(author) ~= 'string' or author == '' then return end
    pageState.ctxAuthor = author
    if not pageState.ctxMenu then
        pageState.ctxMenu = CreateFrame('Frame', 'OldKrakenGuildChatAuthorMenu', UIParent, 'UIDropDownMenuTemplate')
        if UIStyle and type(UIStyle.PrepareContextMenu) == 'function' then
            UIStyle.PrepareContextMenu(pageState.ctxMenu)
        else
            pageState.ctxMenu.oldKrakenStyled = true
        end
        UIDropDownMenu_Initialize(pageState.ctxMenu, function(_, level)
            local target = pageState.ctxAuthor
            if not target then return end
            local header = UIDropDownMenu_CreateInfo()
            header.text = target
            header.isTitle = true
            header.notCheckable = true
            UIDropDownMenu_AddButton(header, level)

            local whisper = UIDropDownMenu_CreateInfo()
            whisper.text = T('Шепіт')
            whisper.notCheckable = true
            whisper.func = function()
                if type(ChatFrame_OpenChat) == 'function' then
                    ChatFrame_OpenChat('/w ' .. target .. ' ')
                end
            end
            UIDropDownMenu_AddButton(whisper, level)

            local invite = UIDropDownMenu_CreateInfo()
            invite.text = T('Запросити в групу')
            invite.notCheckable = true
            invite.func = function()
                if OldKraken.InvitePlayer then OldKraken:InvitePlayer(target) end
            end
            UIDropDownMenu_AddButton(invite, level)

            local copy = UIDropDownMenu_CreateInfo()
            copy.text = T('Копіювати нік')
            copy.notCheckable = true
            copy.func = function()
                showCopyDialog(T('Скопіювати нік (Ctrl+C)'), target)
            end
            UIDropDownMenu_AddButton(copy, level)
        end, 'MENU')
    end
    if type(ToggleDropDownMenu) == 'function' then
        if UIStyle and type(UIStyle.PrepareContextMenu) == 'function' then
            UIStyle.PrepareContextMenu(pageState.ctxMenu)
        end
        ToggleDropDownMenu(1, nil, pageState.ctxMenu, 'cursor', 0, 0)
        local list = _G and _G.DropDownList1
        if list and list.IsShown and list:IsShown() then
            if UIStyle and type(UIStyle.StyleDropDownList) == 'function' then
                UIStyle.StyleDropDownList(list)
            end
            if type(GetCursorPosition) == 'function' and type(list.ClearAllPoints) == 'function'
                and type(list.SetPoint) == 'function' and type(list.GetEffectiveScale) == 'function' then
                local cx, cy = GetCursorPosition()
                local eff = tonumber((list:GetEffectiveScale())) or 1
                if cx and cy and eff > 0 then
                    list:ClearAllPoints()
                    list:SetPoint('TOPLEFT', UIParent, 'BOTTOMLEFT', cx / eff, cy / eff)
                end
            end
        end
    end
end

local function syncScrollbar()
    local sb = pageState.scrollbar
    local feed = pageState.feed
    if not sb or not feed then return end
    local maxScroll = 0
    if type(feed.GetMaxScrollRange) == 'function' then
        maxScroll = tonumber(feed:GetMaxScrollRange()) or 0
    elseif type(feed.GetNumMessages) == 'function' then
        maxScroll = math.max(0, (tonumber(feed:GetNumMessages()) or 0) - 1)
    end
    local offset = (type(feed.GetScrollOffset) == 'function' and tonumber(feed:GetScrollOffset())) or 0
    pageState.syncingScroll = true
    pageState.maxScroll = maxScroll
    if sb.SetMinMaxValues then sb:SetMinMaxValues(0, maxScroll) end
    if sb.SetValue then sb:SetValue(math.max(0, maxScroll - offset)) end
    if sb.SetShown then sb:SetShown(maxScroll > 0) end
    pageState.syncingScroll = false
end

local MENTION_HIGHLIGHT_HEX = 'ffd966'
local MENTION_NAME_HEX = '5ef2e4'

local function isAsciiWordByte(b)
    return (b >= 48 and b <= 57) or (b >= 65 and b <= 90) or (b >= 97 and b <= 122) or b == 95
end

local function decodeUtf8Codepoint(str, pos)
    local first = string.byte(str, pos)
    if not first then return nil end
    if first < 128 then return first, pos + 1 end

    local count, codepoint, minimum
    if first >= 194 and first <= 223 then
        count, codepoint, minimum = 2, first - 192, 128
    elseif first >= 224 and first <= 239 then
        count, codepoint, minimum = 3, first - 224, 2048
    elseif first >= 240 and first <= 244 then
        count, codepoint, minimum = 4, first - 240, 65536
    else
        return nil
    end

    for offset = 1, count - 1 do
        local byte = string.byte(str, pos + offset)
        if not byte or byte < 128 or byte > 191 then return nil end
        codepoint = codepoint * 64 + byte - 128
    end

    if codepoint < minimum or codepoint > 1114111
        or (codepoint >= 55296 and codepoint <= 57343) then
        return nil
    end
    return codepoint, pos + count
end

local function isUnicodeSeparatorOrPunctuation(codepoint)
    if codepoint == 160 or codepoint == 5760
        or (codepoint >= 8192 and codepoint <= 8202)
        or codepoint == 8232 or codepoint == 8233 or codepoint == 8239
        or codepoint == 8287 or codepoint == 12288 then
        return true
    end

    if codepoint == 161 or codepoint == 167 or codepoint == 171
        or codepoint == 182 or codepoint == 183 or codepoint == 187
        or codepoint == 191 or codepoint == 894 or codepoint == 903
        or (codepoint >= 1370 and codepoint <= 1375)
        or codepoint == 1417 or codepoint == 1418
        or codepoint == 1470 or codepoint == 1472 or codepoint == 1475 or codepoint == 1478
        or (codepoint >= 1545 and codepoint <= 1546)
        or (codepoint >= 1548 and codepoint <= 1549)
        or (codepoint >= 1563 and codepoint <= 1567)
        or (codepoint >= 1642 and codepoint <= 1645)
        or codepoint == 1748 or (codepoint >= 2404 and codepoint <= 2405)
        or codepoint == 3663 or (codepoint >= 3674 and codepoint <= 3675)
        or (codepoint >= 3841 and codepoint <= 3851)
        or (codepoint >= 4170 and codepoint <= 4175)
        or (codepoint >= 4960 and codepoint <= 4968)
        or (codepoint >= 6094 and codepoint <= 6095)
        or (codepoint >= 7124 and codepoint <= 7130)
        or (codepoint >= 8208 and codepoint <= 8303)
        or (codepoint >= 11776 and codepoint <= 11903)
        or (codepoint >= 12289 and codepoint <= 12351)
        or (codepoint >= 65104 and codepoint <= 65135)
        or (codepoint >= 65281 and codepoint <= 65295)
        or (codepoint >= 65306 and codepoint <= 65312)
        or (codepoint >= 65339 and codepoint <= 65344)
        or (codepoint >= 65371 and codepoint <= 65381)
        or (codepoint >= 9728 and codepoint <= 10175)
        or (codepoint >= 127744 and codepoint <= 129791) then
        return true
    end
    return false
end

local function isWordCodepoint(codepoint)
    if codepoint < 128 then return isAsciiWordByte(codepoint) end
    -- Unknown non-ASCII codepoints are treated as word characters (fail closed).
    return not isUnicodeSeparatorOrPunctuation(codepoint)
end

local function isWordBoundaryBefore(str, pos)
    if pos <= 1 then return true end
    local startPos = pos - 1
    local byte = string.byte(str, startPos)
    local continuationCount = 0
    while byte and byte >= 128 and byte <= 191 and continuationCount < 3 do
        startPos = startPos - 1
        continuationCount = continuationCount + 1
        byte = string.byte(str, startPos)
    end
    if not byte then return true end

    local codepoint, nextPos = decodeUtf8Codepoint(str, startPos)
    if not codepoint or nextPos ~= pos then return false end
    return not isWordCodepoint(codepoint)
end

local function isWordBoundaryAfter(str, endPos)
    if endPos >= #str then return true end
    local codepoint = decodeUtf8Codepoint(str, endPos + 1)
    if not codepoint then return false end
    return not isWordCodepoint(codepoint)
end

local function getCurrentPlayerNameParts()
    if type(UnitName) ~= 'function' then return nil, nil end
    local ok, first, second = pcall(UnitName, 'player')
    if not ok or not isUsableString(first) then return nil, nil end
    first = shortName(first)
    first = string.gsub(first, '^%s*(.-)%s*$', '%1')
    if first == '' then return nil, nil end
    if isUsableString(second) then
        second = shortName(second)
        second = string.gsub(second, '^%s*(.-)%s*$', '%1')
        if second ~= '' and not string.find(first, '%s') then
            return utf8Lower(first .. ' ' .. second), utf8Lower(first)
        end
    end
    local spaceFirst = string.match(first, '^(%S+)%s+%S')
    if spaceFirst then
        return utf8Lower(first), utf8Lower(spaceFirst)
    end
    return utf8Lower(first), utf8Lower(first)
end

local function isMentionOfCurrentPlayer(entry)
    local fullLower, firstLower = getCurrentPlayerNameParts()
    if not fullLower or not firstLower then return false end
    local authorLower = utf8Lower(shortName(entry and entry.a or ''))
    if authorLower ~= '' and authorLower == fullLower then
        return false
    end
    local rawMsg = entry and entry.m or ''
    if not isUsableString(rawMsg) then return false end
    local cleanMsg = utf8Lower(stripWowFormattingForMention(localizeLinks(rawMsg)))
    if cleanMsg == '' then return false end

    local hasSurname = fullLower ~= firstLower
    local rosterNames = hasSurname and getRosterNamesCache() or nil
    local searchFrom = 1
    local fullLen = #fullLower
    while true do
        local s, e = string.find(cleanMsg, firstLower, searchFrom, true)
        if not s then break end
        if isWordBoundaryBefore(cleanMsg, s) then
            if hasSurname and string.sub(cleanMsg, s, s + fullLen - 1) == fullLower and isWordBoundaryAfter(cleanMsg, s + fullLen - 1) then
                return true
            end
            if isWordBoundaryAfter(cleanMsg, e) then
                local suppressed = false
                if rosterNames then
                    local afterSpace, nextWord = string.match(cleanMsg, '^(%s+)([^%s%c%p]+)', e + 1)
                    if afterSpace and nextWord then
                        local candidateFull = firstLower .. ' ' .. nextWord
                        if candidateFull ~= fullLower and rosterNames[candidateFull] then
                            suppressed = true
                        end
                    end
                end
                if not suppressed then
                    return true
                end
            end
        end
        searchFrom = e + 1
    end
    return false
end

local function highlightPlainSegment(segment, fullLower, firstLower, rosterNames)
    if segment == '' then return '', false end
    local lowerSeg = utf8Lower(segment)
    local hasSurname = fullLower ~= firstLower
    local fullLen = #fullLower
    local out = {}
    local cursor = 1
    local searchFrom = 1
    local matched = false

    while true do
        local s, e = string.find(lowerSeg, firstLower, searchFrom, true)
        if not s then break end
        local matchEnd = nil
        if isWordBoundaryBefore(lowerSeg, s) then
            if hasSurname and string.sub(lowerSeg, s, s + fullLen - 1) == fullLower and isWordBoundaryAfter(lowerSeg, s + fullLen - 1) then
                matchEnd = s + fullLen - 1
            elseif isWordBoundaryAfter(lowerSeg, e) then
                local suppressed = false
                if rosterNames then
                    local afterSpace, nextWord = string.match(lowerSeg, '^(%s+)([^%s%c%p]+)', e + 1)
                    if afterSpace and nextWord then
                        local candidateFull = firstLower .. ' ' .. nextWord
                        if candidateFull ~= fullLower and rosterNames[candidateFull] then
                            suppressed = true
                        end
                    end
                end
                if not suppressed then
                    matchEnd = e
                end
            end
        end
        if matchEnd then
            matched = true
            if s > cursor then
                out[#out + 1] = string.sub(segment, cursor, s - 1)
            end
            out[#out + 1] = '|cff' .. MENTION_NAME_HEX .. string.sub(segment, s, matchEnd) .. '|r|cff' .. MENTION_HIGHLIGHT_HEX
            cursor = matchEnd + 1
            searchFrom = matchEnd + 1
        else
            searchFrom = e + 1
        end
    end

    if not matched then return segment, false end
    if cursor <= #segment then
        out[#out + 1] = string.sub(segment, cursor)
    end
    return table.concat(out), true
end

local function highlightMentionText(msg)
    if not isUsableString(msg) then return msg end
    local fullLower, firstLower = getCurrentPlayerNameParts()
    if not fullLower or not firstLower then
        local colored = string.gsub(msg, '|r', '|r|cff' .. MENTION_HIGHLIGHT_HEX)
        return '|cff' .. MENTION_HIGHLIGHT_HEX .. colored .. '|r'
    end
    local rosterNames = (fullLower ~= firstLower) and getRosterNamesCache() or nil
    local out = {}
    local pos = 1
    local len = #msg
    while pos <= len do
        local pipe = string.find(msg, '|', pos, true)
        if not pipe then
            local seg = highlightPlainSegment(string.sub(msg, pos), fullLower, firstLower, rosterNames)
            out[#out + 1] = seg
            break
        end
        if pipe > pos then
            local seg = highlightPlainSegment(string.sub(msg, pos, pipe - 1), fullLower, firstLower, rosterNames)
            out[#out + 1] = seg
        end
        local nextChar = string.sub(msg, pipe + 1, pipe + 1)
        if nextChar == 'r' then
            out[#out + 1] = '|r|cff' .. MENTION_HIGHLIGHT_HEX
            pos = pipe + 2
        elseif nextChar == 'c' and string.match(msg, '|c%x%x%x%x%x%x%x%x', pipe) then
            out[#out + 1] = string.sub(msg, pipe, pipe + 9)
            pos = pipe + 10
        elseif nextChar == 'H' then
            local _, hEnd = string.find(msg, '|H[^|]*|h.-|h', pipe)
            if hEnd then
                out[#out + 1] = string.sub(msg, pipe, hEnd)
                pos = hEnd + 1
            else
                out[#out + 1] = '|'
                pos = pipe + 1
            end
        elseif nextChar == 'T' then
            local _, tEnd = string.find(msg, '|T[^|]*|t', pipe)
            if tEnd then
                out[#out + 1] = string.sub(msg, pipe, tEnd)
                pos = tEnd + 1
            else
                out[#out + 1] = '|'
                pos = pipe + 1
            end
        else
            out[#out + 1] = '|'
            pos = pipe + 1
        end
    end
    return '|cff' .. MENTION_HIGHLIGHT_HEX .. table.concat(out) .. '|r'
end

local function formatFeedLine(e)
    local author = e.a or '?'
    local lvl = type(e.l) == 'number' and e.l > 0 and e.l or nil
    local levelPrefix = lvl and ('|cffc2baa8[' .. tostring(lvl) .. ']|r  ') or ''
    local msg = localizeLinks(e.m or '', true)
    local gfc = OldKraken.GroupFinderChat
    if gfc and type(gfc.FormatAnnouncement) == 'function' then
        local formatted = gfc:FormatAnnouncement(msg)
        if type(formatted) == 'string' and formatted ~= '' then
            msg = formatted
        end
    end
    if isMentionOfCurrentPlayer(e) then
        msg = highlightMentionText(msg)
    end
    return string.format(
        '|cff8b96a8%s|r  %s|cff%s|Hplayer:%s|h[%s]|h:|r %s',
        timeLabelFor(e.t),
        levelPrefix,
        classHex(e.c),
        author,
        author,
        msg
    )
end

local function appendEntryToFeed(feed, e, todayKey, yesterdayKey)
    local dk = dayKeyFor(e.t)
    if dk ~= '' and dk ~= pageState.lastDayKey then
        pageState.lastDayKey = dk
        feed:AddMessage(' ')
        feed:AddMessage('|cffe0b052——— ' .. dayLabelFor(e.t, todayKey, yesterdayKey) .. ' ———|r')
    end
    feed:AddMessage(formatFeedLine(e))
end

local function renderMessages()
    if not pageState.frame then return end
    local searchText = pageState.searchBox and pageState.searchBox:GetText() or ''
    if pageState.searchHint then
        local focused = pageState.searchBox and pageState.searchBox.HasFocus and pageState.searchBox:HasFocus()
        pageState.searchHint:SetShown(searchText == '' and not focused)
    end
    local list, total = GuildChat:GetEntries(searchText)
    pageState.lastVisible = list
    pageState.visibleCount = #list
    pageState.lastDayKey = ''
    pageState.hadEmptyPlaceholder = false
    pendingItemIds = nil

    local feed = pageState.feed
    if feed and type(feed.Clear) == 'function' and type(feed.AddMessage) == 'function' then
        local wasAtBottom = true
        local prevOffset = 0
        if type(feed.AtBottom) == 'function' then
            wasAtBottom = feed:AtBottom() and true or false
        elseif type(feed.GetScrollOffset) == 'function' then
            prevOffset = tonumber(feed:GetScrollOffset()) or 0
            wasAtBottom = prevOffset == 0
        end
        if not wasAtBottom and type(feed.GetScrollOffset) == 'function' then
            prevOffset = tonumber(feed:GetScrollOffset()) or prevOffset
        end
        feed:Clear()
        local now = serverTime()
        local todayKey = dayKeyFor(now)
        local yesterdayKey = dayKeyFor(now - 86400)
        for i = 1, #list do
            appendEntryToFeed(feed, list[i], todayKey, yesterdayKey)
        end
        if #list == 0 then
            pageState.hadEmptyPlaceholder = true
            feed:AddMessage('|cff8b96a8' .. T('Історія гільдійського чату порожня або за запитом нічого не знайдено.') .. '|r')
        end
        if wasAtBottom then
            if type(feed.ScrollToBottom) == 'function' then feed:ScrollToBottom() end
        elseif prevOffset > 0 and type(feed.SetScrollOffset) == 'function' then
            feed:SetScrollOffset(prevOffset)
        end
    end

    if pageState.countLabel then
        pageState.countLabel:SetText(string.format(T('Показано %d з %d рядків за 7 днів · ПКМ по імені — меню · Shift+коліщатко — на початок / в кінець'), #list, total))
    end
    updateOnlineCount()
    syncScrollbar()
    pageState.dirty = false
end

function GuildChat:MarkDirty()
    pageState.dirty = true
    if pageState.frame and pageState.frame.IsVisible and pageState.frame:IsVisible() then
        renderMessages()
    end
end

function GuildChat:OnMessageAdded(entry, pruned)
    if not pageState.frame or not (pageState.frame.IsVisible and pageState.frame:IsVisible()) then
        pageState.dirty = true
        return
    end
    if pruned or pageState.dirty then
        renderMessages()
        return
    end
    local searchText = pageState.searchBox and pageState.searchBox:GetText() or ''
    local q = utf8Lower(string.gsub(searchText, '^%s*(.-)%s*$', '%1'))
    local matches = true
    if q ~= '' then
        local haystack = utf8Lower((entry.a or '') .. ' ' .. stripWowFormatting(localizeLinks(entry.m or '')))
        matches = string.find(haystack, q, 1, true) ~= nil
    end
    if matches and pageState.hadEmptyPlaceholder then
        renderMessages()
        return
    end
    local bucket = ensureScopeBucket(false)
    local total = bucket and #bucket.entries or 0
    if matches then
        local feed = pageState.feed
        if feed and type(feed.AddMessage) == 'function' then
            local wasAtBottom = true
            if type(feed.AtBottom) == 'function' then
                wasAtBottom = feed:AtBottom() and true or false
            elseif type(feed.GetScrollOffset) == 'function' then
                wasAtBottom = (tonumber(feed:GetScrollOffset()) or 0) == 0
            end
            local now = serverTime()
            appendEntryToFeed(feed, entry, dayKeyFor(now), dayKeyFor(now - 86400))
            if wasAtBottom and type(feed.ScrollToBottom) == 'function' then
                feed:ScrollToBottom()
            end
        end
        if type(pageState.lastVisible) == 'table' and q ~= '' then
            pageState.lastVisible[#pageState.lastVisible + 1] = entry
        end
        pageState.visibleCount = math.min(MAX_ENTRIES, (pageState.visibleCount or 0) + 1)
        syncScrollbar()
    end
    if pageState.countLabel then
        pageState.countLabel:SetText(string.format(T('Показано %d з %d рядків за 7 днів · ПКМ по імені — меню · Shift+коліщатко — на початок / в кінець'), pageState.visibleCount or 0, total))
    end
end

local function createPage(parent)
    local page = CreateFrame('Frame', nil, parent)
    local g = OldKraken.UIHub and OldKraken.UIHub.geometry
    page:SetSize(g and g.pageWidth or 900, g and g.pageHeight or 608)

    local pageW = (g and g.pageWidth or 900) - 4

    local toolbar = UIStyle.PanelFrame(page, 'panelEdge')
    toolbar:SetSize(pageW, 44)
    toolbar:SetPoint('TOPLEFT', page, 'TOPLEFT', 0, -46)

    local searchBox = CreateFrame('EditBox', nil, page, 'InputBoxTemplate')
    UIStyle.Input(searchBox, {rounded = true})
    searchBox:SetSize(400, 28)
    searchBox:SetPoint('LEFT', toolbar, 'LEFT', 10, 0)
    searchBox:SetAutoFocus(false)
    local searchHint = UIStyle.Label(searchBox, T("Пошук у чаті: ім'я чи слово..."), 11, 'mutedText')
    searchHint:SetPoint('LEFT', searchBox, 'LEFT', 12, 0)
    searchBox:SetScript('OnTextChanged', function() renderMessages() end)
    searchBox:SetScript('OnEditFocusGained', function() searchHint:Hide() end)
    searchBox:SetScript('OnEditFocusLost', function(self) searchHint:SetShown((self:GetText() or '') == '') end)
    searchBox:SetScript('OnEscapePressed', function(self) self:ClearFocus() end)

    local copyBtn = CreateFrame('Button', nil, page, 'UIPanelButtonTemplate')
    copyBtn:SetSize(112, 28)
    copyBtn:SetPoint('RIGHT', toolbar, 'RIGHT', -10, 0)
    copyBtn:SetText(T('Копіювати'))
    UIStyle.Button(copyBtn, 'secondary', {rounded = true})
    copyBtn:SetScript('OnClick', function()
        local q = pageState.searchBox and pageState.searchBox:GetText() or ''
        local fresh = GuildChat:GetEntries(q)
        if pageState.dirty and pageState.frame and pageState.frame.IsVisible and pageState.frame:IsVisible() then
            renderMessages()
        end
        local text = GuildChat:FormatPlainText(fresh)
        showCopyDialog(T('Копіювання історії чату (Ctrl+C)'), text)
    end)

    local onlineLabel = UIStyle.Label(toolbar, '', 12, 'mutedText')
    onlineLabel:SetPoint('RIGHT', copyBtn, 'LEFT', -14, 0)

    local feedPanel = UIStyle.PanelFrame(page, 'panelEdge')
    feedPanel:SetPoint('TOPLEFT', toolbar, 'BOTTOMLEFT', 0, -10)
    feedPanel:SetPoint('BOTTOMRIGHT', page, 'BOTTOMRIGHT', -4, 68)
    if feedPanel.fill and type(feedPanel.fill.SetColorTexture) == 'function' then
        feedPanel.fill:SetColorTexture(0.025, 0.032, 0.048, 0.85)
    end
    if type(feedPanel.borderEdges) == 'table' then
        for _, edge in ipairs(feedPanel.borderEdges) do
            if type(edge.SetColorTexture) == 'function' then
                edge:SetColorTexture(0.20, 0.23, 0.29, 0.22)
            end
        end
    end

    local feed = CreateFrame('ScrollingMessageFrame', 'OldKrakenGuildChatFeed', feedPanel)
    feed:SetPoint('TOPLEFT', feedPanel, 'TOPLEFT', 16, -12)
    feed:SetPoint('BOTTOMRIGHT', feedPanel, 'BOTTOMRIGHT', -22, 12)
    if feed.SetFont then feed:SetFont(UIStyle.FontPath('regular'), 13, '') end
    if feed.SetSpacing then feed:SetSpacing(5) end
    if feed.SetTextColor then
        local gc = type(ChatTypeInfo) == 'table' and ChatTypeInfo.GUILD
        feed:SetTextColor(gc and gc.r or 0.25, gc and gc.g or 1.0, gc and gc.b or 0.25)
    end
    if feed.SetJustifyH then feed:SetJustifyH('LEFT') end
    if feed.SetFading then feed:SetFading(false) end
    if feed.SetMaxLines then feed:SetMaxLines(MAX_ENTRIES + 64) end
    if feed.SetIndentedWordWrap then feed:SetIndentedWordWrap(true) end
    if feed.EnableMouseWheel then feed:EnableMouseWheel(true) end
    if feed.SetHyperlinksEnabled then feed:SetHyperlinksEnabled(true) end

    local scrollbar = CreateFrame('Slider', 'OldKrakenGuildChatScrollBar', feedPanel)
    scrollbar:SetWidth(8)
    scrollbar:SetPoint('TOPRIGHT', feedPanel, 'TOPRIGHT', -6, -8)
    scrollbar:SetPoint('BOTTOMRIGHT', feedPanel, 'BOTTOMRIGHT', -6, 8)
    if scrollbar.SetOrientation then scrollbar:SetOrientation('VERTICAL') end
    if scrollbar.SetValueStep then scrollbar:SetValueStep(1) end
    if scrollbar.SetObeyStepOnDrag then scrollbar:SetObeyStepOnDrag(true) end
    if scrollbar.SetMinMaxValues then scrollbar:SetMinMaxValues(0, 0) end
    if scrollbar.SetValue then scrollbar:SetValue(0) end
    if UIStyle.Colors and type(scrollbar.CreateTexture) == 'function' then
        local track = scrollbar:CreateTexture(nil, 'BACKGROUND')
        track:SetAllPoints(scrollbar)
        track:SetColorTexture(unpack(UIStyle.Colors.scrollTrack))
        if type(scrollbar.SetThumbTexture) == 'function' then
            scrollbar:SetThumbTexture('Interface\\Buttons\\WHITE8X8')
            local thumb = type(scrollbar.GetThumbTexture) == 'function' and scrollbar:GetThumbTexture()
            if thumb then
                if thumb.SetSize then thumb:SetSize(6, 36) end
                if thumb.SetColorTexture then thumb:SetColorTexture(unpack(UIStyle.Colors.scrollThumb)) end
            end
        end
    end
    scrollbar:SetScript('OnValueChanged', function(_, val)
        if pageState.syncingScroll or type(feed.SetScrollOffset) ~= 'function' then return end
        local maxScroll = pageState.maxScroll or 0
        feed:SetScrollOffset(math.max(0, math.floor(maxScroll - val + 0.5)))
    end)

    feed:SetScript('OnMouseWheel', function(self, delta)
        if type(IsShiftKeyDown) == 'function' and IsShiftKeyDown() then
            if delta > 0 and self.ScrollToTop then self:ScrollToTop() elseif delta < 0 and self.ScrollToBottom then self:ScrollToBottom() end
            syncScrollbar()
            return
        end
        if delta > 0 and self.ScrollUp then self:ScrollUp() elseif delta < 0 and self.ScrollDown then self:ScrollDown() end
        syncScrollbar()
    end)
    feed:SetScript('OnHyperlinkClick', function(self, link, text, button)
        local isShift = (type(IsShiftKeyDown) == 'function' and IsShiftKeyDown())
            or (type(IsModifiedClick) == 'function' and IsModifiedClick('CHATLINK'))
        if type(link) == 'string' and string.sub(link, 1, 7) == 'player:' then
            local target = string.match(link, '^player:([^:]+)')
            if target and target ~= '' then
                if isShift and button == 'LeftButton' then
                    if isComposeActive() then
                        insertIntoCompose(target)
                        return
                    end
                    if type(ChatEdit_GetActiveWindow) == 'function' and ChatEdit_GetActiveWindow() then
                        if type(ChatFrameUtil) == 'table' and type(ChatFrameUtil.InsertLink) == 'function' then
                            ChatFrameUtil.InsertLink(target)
                            return
                        elseif type(ChatEdit_InsertLink) == 'function' then
                            ChatEdit_InsertLink(target)
                            return
                        end
                    end
                    if type(SetItemRef) == 'function' then
                        pcall(SetItemRef, link, text, button, self)
                    end
                    return
                elseif button == 'RightButton' then
                    openAuthorMenu(target)
                elseif type(ChatFrame_OpenChat) == 'function' then
                    ChatFrame_OpenChat('/w ' .. target .. ' ')
                end
            end
            return
        end
        if isShift and button == 'LeftButton' and type(text) == 'string' and text ~= '' then
            if isComposeActive() then
                insertIntoCompose(text)
                return
            end
        end
        if OldKraken.GroupFinderChat and type(OldKraken.GroupFinderChat.HandleLink) == 'function' then
            if OldKraken.GroupFinderChat:HandleLink(link) then
                return
            end
        elseif link == 'oldkraken:groups' and OldKraken.GroupFinder and type(OldKraken.GroupFinder.Show) == 'function' then
            OldKraken.GroupFinder:Show('all')
            return
        elseif link == 'oldkraken:events' and OldKraken.GuildEvents and type(OldKraken.GuildEvents.Show) == 'function' then
            OldKraken.GuildEvents:Show()
            return
        end
        if type(ItemRefTooltip) == 'table' and ItemRefTooltip.IsShown and ItemRefTooltip:IsShown() and pageState.lastItemRefLink == link then
            if type(HideUIPanel) == 'function' then
                HideUIPanel(ItemRefTooltip)
            elseif ItemRefTooltip.Hide then
                ItemRefTooltip:Hide()
            end
            pageState.lastItemRefLink = nil
            return
        end
        if type(SetItemRef) == 'function' then
            pcall(SetItemRef, link, text, button, self)
            if type(ItemRefTooltip) == 'table' and ItemRefTooltip.IsShown and ItemRefTooltip:IsShown() then
                pageState.lastItemRefLink = link
            else
                pageState.lastItemRefLink = nil
            end
        end
    end)

    local compose = CreateFrame('EditBox', nil, page, 'InputBoxTemplate')
    UIStyle.Input(compose, {rounded = true})
    compose:SetHeight(32)
    compose:SetPoint('TOPLEFT', feedPanel, 'BOTTOMLEFT', 0, -10)
    compose:SetPoint('TOPRIGHT', feedPanel, 'BOTTOMRIGHT', -120, -10)
    compose:SetAutoFocus(false)
    if type(compose.SetMaxBytes) == 'function' then pcall(compose.SetMaxBytes, compose, MAX_GUILD_CHAT_BYTES) end
    local composeHint = UIStyle.Label(compose, T('Гільдія: повідомлення в гільдчат... (Enter — надіслати)'), 11, 'mutedText')
    composeHint:SetPoint('LEFT', compose, 'LEFT', 12, 0)
    local byteCounter = UIStyle.Label(page, '0 / ' .. MAX_GUILD_CHAT_BYTES, 11, 'mutedText')
    local function updateByteCounter(txt)
        local n = #(txt or '')
        byteCounter:SetText(n .. ' / ' .. MAX_GUILD_CHAT_BYTES)
        if type(byteCounter.SetTextColor) == 'function' then
            if n >= MAX_GUILD_CHAT_BYTES then
                byteCounter:SetTextColor(0.95, 0.35, 0.35, 1)
            elseif n >= 220 then
                byteCounter:SetTextColor(0.95, 0.78, 0.35, 1)
            else
                local m = UIStyle.Colors and UIStyle.Colors.mutedText
                if m then byteCounter:SetTextColor(m[1], m[2], m[3], m[4] or 1) end
            end
        end
    end
    local trimmingCompose = false
    compose:SetScript('OnTextChanged', function(self)
        local txt = self:GetText() or ''
        if not trimmingCompose and #txt > MAX_GUILD_CHAT_BYTES then
            trimmingCompose = true
            local clipped = trimUtf8ToBytes(txt, MAX_GUILD_CHAT_BYTES)
            self:SetText(clipped)
            if type(self.SetCursorPosition) == 'function' then pcall(self.SetCursorPosition, self, #clipped) end
            txt = clipped
            trimmingCompose = false
        end
        local focused = self.HasFocus and self:HasFocus()
        composeHint:SetShown(txt == '' and not focused)
        updateByteCounter(txt)
    end)
    compose:SetScript('OnEditFocusGained', function() composeHint:Hide() end)
    compose:SetScript('OnEditFocusLost', function(self)
        local txt = self:GetText() or ''
        composeHint:SetShown(txt == '')
        updateByteCounter(txt)
    end)
    local function submitCompose()
        local msg = compose:GetText() or ''
        if GuildChat:SendMessage(msg) then
            compose:SetText('')
            compose:ClearFocus()
        end
    end
    compose:SetScript('OnEnterPressed', submitCompose)
    compose:SetScript('OnEscapePressed', function(self) self:ClearFocus() end)

    local sendBtn = CreateFrame('Button', nil, page, 'UIPanelButtonTemplate')
    sendBtn:SetSize(112, 32)
    sendBtn:SetPoint('LEFT', compose, 'RIGHT', 8, 0)
    sendBtn:SetText(T('Надіслати'))
    UIStyle.Button(sendBtn, 'primary', {rounded = true})
    sendBtn:SetScript('OnClick', submitCompose)
    byteCounter:SetPoint('TOPRIGHT', sendBtn, 'BOTTOMRIGHT', -2, -6)

    local countLabel = UIStyle.Label(page, '', 11, 'mutedText')
    countLabel:SetPoint('TOPLEFT', compose, 'BOTTOMLEFT', 2, -6)

    page:SetScript('OnShow', function()
        if pageState.dirty then
            renderMessages()
        else
            updateOnlineCount()
        end
    end)

    local switcher = OldKraken.ChatLayoutSwitcher
    if switcher and type(switcher.HookEditBox) == 'function' then
        switcher:HookEditBox(searchBox)
        switcher:HookEditBox(compose)
    end

    pageState.frame = page
    pageState.searchBox = searchBox
    pageState.searchHint = searchHint
    pageState.onlineLabel = onlineLabel
    pageState.feed = feed
    pageState.scrollbar = scrollbar
    pageState.compose = compose
    pageState.byteCounter = byteCounter
    pageState.updateByteCounter = updateByteCounter
    pageState.countLabel = countLabel
    installChatLinkHook()
    renderMessages()
    return page
end

function GuildChat:Show()
    local hub = OldKraken.UIHub
    if hub and type(hub.ShowPage) == 'function' then
        hub:ShowPage('chat')
        return true
    end
    return false
end

function GuildChat:Toggle()
    local hub = OldKraken.UIHub
    if hub and type(hub.Toggle) == 'function' then
        hub:Toggle('chat')
        return true
    end
    return false
end

local eventFrame = CreateFrame('Frame')
pcall(eventFrame.RegisterEvent, eventFrame, 'CHAT_MSG_GUILD')
pcall(eventFrame.RegisterEvent, eventFrame, 'GUILD_ROSTER_UPDATE')
pcall(eventFrame.RegisterEvent, eventFrame, 'GET_ITEM_INFO_RECEIVED')
pcall(eventFrame.RegisterEvent, eventFrame, 'QUEST_DATA_LOAD_RESULT')
eventFrame:SetScript('OnEvent', function(_, event, arg1, arg2, _, _, _, _, _, _, _, _, _, guid)
    local t0 = OldKraken and OldKraken.perfEnabled and type(debugprofilestop) == 'function' and debugprofilestop() or nil
    if event == 'CHAT_MSG_GUILD' then
        GuildChat:RecordMessage(arg1, arg2, guid)
    elseif event == 'GUILD_ROSTER_UPDATE' then
        classCache = {}
        levelCache = {}
        rosterNamesCache = nil
        if pageState.frame and pageState.frame.IsVisible and pageState.frame:IsVisible() then
            updateOnlineCount()
        end
    elseif event == 'GET_ITEM_INFO_RECEIVED' or event == 'QUEST_DATA_LOAD_RESULT' then
        local id = tonumber(arg1)
        local key = id and ((event == 'QUEST_DATA_LOAD_RESULT' and 'quest:' or 'item:') .. id)
        if key and pendingItemIds and pendingItemIds[key] then
            pendingItemIds[key] = nil
            if arg2 ~= false then
                if pageState.frame and pageState.frame.IsVisible and pageState.frame:IsVisible() then
                    if not itemRefreshPending and type(C_Timer) == 'table' and type(C_Timer.After) == 'function' then
                        itemRefreshPending = true
                        C_Timer.After(0.05, function()
                            itemRefreshPending = false
                            if pageState.frame and pageState.frame.IsVisible and pageState.frame:IsVisible() then
                                renderMessages()
                            else
                                pageState.dirty = true
                            end
                        end)
                    elseif not itemRefreshPending then
                        renderMessages()
                    end
                else
                    pageState.dirty = true
                end
            end
        end
    end
    if t0 and OldKraken.PerfRecord then OldKraken:PerfRecord('chat.event', debugprofilestop() - t0) end
end)

OldKraken:On('INITIALIZED', function()
    local db = OldKraken.DB
    local guilds = type(db) == 'table' and type(db.guildChat) == 'table' and type(db.guildChat.guilds) == 'table' and db.guildChat.guilds
    if guilds then
        local now = serverTime()
        for _, bucket in pairs(guilds) do
            if type(bucket) == 'table' and type(bucket.entries) == 'table' then
                pruneEntries(bucket.entries, now)
            end
        end
    end
    pageState.dirty = true
end)

OldKraken:On('ITEM_LINK_LOCALE_SETTING', function()
    if not isItemLinkLocalizationEnabled() then
        pendingItemIds = nil
        itemRefreshPending = false
    end
    if pageState.frame and pageState.frame.IsVisible and pageState.frame:IsVisible() then
        renderMessages()
    else
        pageState.dirty = true
    end
end)

if OldKraken.UIHub and OldKraken.UIHub.RegisterPage then
    OldKraken.UIHub:RegisterPage('chat', 'Чат', '02', createPage)
end
