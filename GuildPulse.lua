-- Guild Pulse ("00 Огляд") UIHub landing page.
-- Strictly read-only: reads cached local states from existing modules with zero
-- network traffic, zero timers, zero polling, and zero SavedVariables writes.
local T = OldKraken.Translate or function(text) return text end
local UIStyle = OldKraken.UIStyle or {}
local Pulse = {}
OldKraken.GuildPulse = Pulse

local PAGE_WIDTH, PAGE_HEIGHT = 900, 608
local TOP_Y = -46
local TOP_H = 44
local COL_W = 442
local COL_GAP = 16
local RIGHT_X = COL_W + COL_GAP

local REFRESH_EVENTS = {
    'GROUP_FINDER_CHANGED',
    'GROUP_FINDER_OFFLINE_CHANGED',
    'GUILD_EVENTS_CHANGED',
    'GUILD_STATICS_CHANGED',
    'ROSTER_ADDON_CHANGED',
    'GUILD_ROSTER_ALTS_UPDATED',
    'WORKSHOP_ORDERS_CHANGED',
}

local HISTORY_LABELS = {
    invite = 'Запрошення',
    join = 'Вступ',
    promote = 'Підвищення',
    demote = 'Пониження',
    remove = 'Виключення',
    quit = 'Вихід',
}

local HISTORY_COLORS = {
    invite = {0.55, 0.78, 0.98},
    join = {0.35, 0.85, 0.45},
    promote = {0.92, 0.78, 0.30},
    demote = {0.92, 0.58, 0.28},
    remove = {0.92, 0.35, 0.35},
    quit = {0.75, 0.75, 0.80},
}

local DEFAULT_COLORS = {
    brandGold = {0.88, 0.69, 0.32, 1},
    panel = {0.055, 0.07, 0.095, 0.96},
    panelEdge = {0.33, 0.26, 0.14, 0.68},
    buttonEdge = {0.20, 0.23, 0.29, 0.85},
    divider = {0.20, 0.23, 0.29, 0.85},
    hover = {1, 1, 1, 0.06},
    text = {0.93, 0.94, 0.96},
    mutedText = {0.63, 0.67, 0.73},
    online = {0.41, 0.86, 0.55},
    white = {1, 1, 1},
}

local pageFrame = nil
local ui = {}
local listenersRegistered = false
local lastSnapshot = nil
local lastMode = nil

local function getColor(name)
    local colors = UIStyle.Colors
    if type(colors) == 'table' and type(colors[name]) == 'table' then
        return colors[name]
    end
    return DEFAULT_COLORS[name] or DEFAULT_COLORS.text
end

local function classRGB(classFile)
    local map = type(RAID_CLASS_COLORS) == 'table' and RAID_CLASS_COLORS or nil
    local c = map and classFile and map[classFile] or nil
    if c then return c.r or 1, c.g or 1, c.b or 1 end
    local text = getColor('text')
    return text[1], text[2], text[3]
end

local function classHex(classFile)
    local r, g, b = classRGB(classFile)
    return string.format('ff%02x%02x%02x', math.floor(r * 255), math.floor(g * 255), math.floor(b * 255))
end

local function setShown(frame, shown)
    if not frame then return end
    if type(frame.SetShown) == 'function' then
        frame:SetShown(shown == true)
    elseif shown then
        if type(frame.Show) == 'function' then frame:Show() end
    else
        if type(frame.Hide) == 'function' then frame:Hide() end
    end
end

local function makeLabel(parent, size, bold, color)
    local fs = parent:CreateFontString(nil, 'OVERLAY', 'GameFontHighlight')
    local fontSize = size or 12
    if type(UIStyle.Font) == 'function' then UIStyle.Font(fs, fontSize, bold) end
    if color then fs:SetTextColor(color[1], color[2], color[3], color[4] or 1) end
    if type(fs.SetHeight) == 'function' then fs:SetHeight(math.ceil(fontSize * 1.4)) end
    if type(fs.SetWordWrap) == 'function' then fs:SetWordWrap(false) end
    return fs
end

local function makePanel(parent, x, y, w, h, edgeKey)
    local panel
    if type(UIStyle.PanelFrame) == 'function' then
        panel = UIStyle.PanelFrame(parent, edgeKey or 'panelEdge')
    else
        panel = CreateFrame('Frame', nil, parent)
        if type(UIStyle.Panel) == 'function' then UIStyle.Panel(panel, 0, 0, w, h) end
    end
    panel:SetSize(w, h)
    panel:SetPoint('TOPLEFT', parent, 'TOPLEFT', x, y)
    return panel
end

local function makeButton(parent, text, w, h, variant, onClick)
    local btn = CreateFrame('Button', nil, parent, 'UIPanelButtonTemplate')
    if type(UIStyle.Button) == 'function' then
        UIStyle.Button(btn, variant, {rounded = true})
    end
    btn:SetSize(w, h)
    btn:SetText(text)
    if type(onClick) == 'function' then btn:SetScript('OnClick', onClick) end
    return btn
end

local function makeLinkButton(parent, text, w, onClick)
    local btn = CreateFrame('Button', nil, parent)
    btn:SetSize(w, 20)
    local lbl = makeLabel(btn, 11, false, {0.54, 0.70, 0.98})
    lbl:SetAllPoints(btn)
    lbl:SetJustifyH('RIGHT')
    lbl:SetText(text)
    btn.label = lbl
    btn:SetScript('OnEnter', function()
        local white = getColor('white')
        lbl:SetTextColor(white[1], white[2], white[3])
    end)
    btn:SetScript('OnLeave', function()
        lbl:SetTextColor(0.54, 0.70, 0.98)
    end)
    if type(onClick) == 'function' then btn:SetScript('OnClick', onClick) end
    return btn
end

local function makeDivider(parent, y, inset)
    local pad = inset or 1
    local line = parent:CreateTexture(nil, 'ARTWORK')
    line:SetPoint('TOPLEFT', parent, 'TOPLEFT', pad, y)
    line:SetPoint('TOPRIGHT', parent, 'TOPRIGHT', -pad, y)
    line:SetHeight(1)
    local div = getColor('divider')
    line:SetColorTexture(div[1], div[2], div[3], div[4] or 0.85)
    return line
end

local function makeDot(parent, size, color)
    local dot = parent:CreateTexture(nil, 'ARTWORK')
    dot:SetSize(size, size)
    dot:SetColorTexture(color[1], color[2], color[3], color[4] or 1)
    return dot
end

local function makeRowButton(parent, x, y, w, h)
    local row = CreateFrame('Button', nil, parent)
    row:SetSize(w, h)
    row:SetPoint('TOPLEFT', parent, 'TOPLEFT', x, y)
    local bg = row:CreateTexture(nil, 'BACKGROUND', nil, -1)
    bg:SetAllPoints(row)
    bg:SetColorTexture(0.035, 0.047, 0.07, 0.92)
    row.cardBg = bg
    local borderCol = {0.16, 0.21, 0.30, 0.65}
    local topB = row:CreateTexture(nil, 'BORDER')
    topB:SetPoint('TOPLEFT', row, 'TOPLEFT', 0, 0)
    topB:SetPoint('TOPRIGHT', row, 'TOPRIGHT', 0, 0)
    topB:SetHeight(1)
    topB:SetColorTexture(borderCol[1], borderCol[2], borderCol[3], borderCol[4])
    local botB = row:CreateTexture(nil, 'BORDER')
    botB:SetPoint('BOTTOMLEFT', row, 'BOTTOMLEFT', 0, 0)
    botB:SetPoint('BOTTOMRIGHT', row, 'BOTTOMRIGHT', 0, 0)
    botB:SetHeight(1)
    botB:SetColorTexture(borderCol[1], borderCol[2], borderCol[3], borderCol[4])
    local leftB = row:CreateTexture(nil, 'BORDER')
    leftB:SetPoint('TOPLEFT', row, 'TOPLEFT', 0, -1)
    leftB:SetPoint('BOTTOMLEFT', row, 'BOTTOMLEFT', 0, 1)
    leftB:SetWidth(1)
    leftB:SetColorTexture(borderCol[1], borderCol[2], borderCol[3], borderCol[4])
    local rightB = row:CreateTexture(nil, 'BORDER')
    rightB:SetPoint('TOPRIGHT', row, 'TOPRIGHT', 0, -1)
    rightB:SetPoint('BOTTOMRIGHT', row, 'BOTTOMRIGHT', 0, 1)
    rightB:SetWidth(1)
    rightB:SetColorTexture(borderCol[1], borderCol[2], borderCol[3], borderCol[4])
    local hover = row:CreateTexture(nil, 'BACKGROUND')
    hover:SetAllPoints(row)
    local hc = getColor('hover')
    hover:SetColorTexture(hc[1], hc[2], hc[3], hc[4] or 0.09)
    hover:Hide()
    row.hoverBg = hover
    row:SetScript('OnEnter', function(self) if self.hoverBg then self.hoverBg:Show() end end)
    row:SetScript('OnLeave', function(self) if self.hoverBg then self.hoverBg:Hide() end end)
    row:Hide()
    return row
end

local function makePillBadge(parent, w, h, bgR, bgG, bgB, bgA, brR, brG, brB, brA)
    local pill = CreateFrame('Frame', nil, parent)
    pill:SetSize(w, h)
    local bg = pill:CreateTexture(nil, 'BACKGROUND')
    bg:SetAllPoints(pill)
    bg:SetColorTexture(bgR or 0.08, bgG or 0.11, bgB or 0.16, bgA or 0.92)
    local bCol = {brR or 0.24, brG or 0.30, brB or 0.42, brA or 0.75}
    local topB = pill:CreateTexture(nil, 'BORDER')
    topB:SetPoint('TOPLEFT', pill, 'TOPLEFT', 0, 0)
    topB:SetPoint('TOPRIGHT', pill, 'TOPRIGHT', 0, 0)
    topB:SetHeight(1)
    topB:SetColorTexture(bCol[1], bCol[2], bCol[3], bCol[4])
    local botB = pill:CreateTexture(nil, 'BORDER')
    botB:SetPoint('BOTTOMLEFT', pill, 'BOTTOMLEFT', 0, 0)
    botB:SetPoint('BOTTOMRIGHT', pill, 'BOTTOMRIGHT', 0, 0)
    botB:SetHeight(1)
    botB:SetColorTexture(bCol[1], bCol[2], bCol[3], bCol[4])
    local leftB = pill:CreateTexture(nil, 'BORDER')
    leftB:SetPoint('TOPLEFT', pill, 'TOPLEFT', 0, -1)
    leftB:SetPoint('BOTTOMLEFT', pill, 'BOTTOMLEFT', 0, 1)
    leftB:SetWidth(1)
    leftB:SetColorTexture(bCol[1], bCol[2], bCol[3], bCol[4])
    local rightB = pill:CreateTexture(nil, 'BORDER')
    rightB:SetPoint('TOPRIGHT', pill, 'TOPRIGHT', 0, -1)
    rightB:SetPoint('BOTTOMRIGHT', pill, 'BOTTOMRIGHT', 0, 1)
    rightB:SetWidth(1)
    rightB:SetColorTexture(bCol[1], bCol[2], bCol[3], bCol[4])
    return pill
end

local function makeCardHeader(card, titleText, linkText, linkWidth, onLink)
    local title = makeLabel(card, 13, true, getColor('brandGold'))
    title:SetPoint('TOPLEFT', card, 'TOPLEFT', 14, -10)
    title:SetText(titleText)
    card.title = title

    local meta = makeLabel(card, 11, false, getColor('mutedText'))
    meta:SetPoint('LEFT', title, 'RIGHT', 8, 0)
    meta:SetText('')
    card.meta = meta

    if linkText and onLink then
        local link = makeLinkButton(card, linkText, linkWidth or 88, onLink)
        link:SetPoint('TOPRIGHT', card, 'TOPRIGHT', -12, -9)
        card.link = link
    end
    makeDivider(card, -32, 1)
    return card
end

-- Safe navigation helpers (never trigger RequestLog or RequestUpdate).
local function openGroups(tab)
    local finder = OldKraken.GroupFinder
    if finder and type(finder.ShowReadOnly) == 'function' then
        finder:ShowReadOnly(tab or 'all')
    elseif OldKraken.UIHub and type(OldKraken.UIHub.ShowPage) == 'function' then
        OldKraken.UIHub:ShowPage('groups')
    end
end

local function openLfgSignup()
    local finder = OldKraken.GroupFinder
    if finder and type(finder.OpenLfgSignupReadOnly) == 'function' then
        finder:OpenLfgSignupReadOnly()
    else
        openGroups('lfg')
    end
end

local function openEvents(eventKey)
    local events = OldKraken.GuildEvents
    if events and type(events.ShowReadOnly) == 'function' then
        events:ShowReadOnly(eventKey)
    elseif OldKraken.UIHub and type(OldKraken.UIHub.ShowPage) == 'function' then
        OldKraken.UIHub:ShowPage('events')
    end
end

local function openWorkshopOrders()
    local wk = OldKraken.Workshop
    if wk and type(wk.Show) == 'function' then
        wk:Show('orders')
    elseif OldKraken.WorkshopOrders and type(OldKraken.WorkshopOrders.Show) == 'function' then
        OldKraken.WorkshopOrders:Show()
    elseif OldKraken.UIHub and type(OldKraken.UIHub.ShowPage) == 'function' then
        OldKraken.UIHub:ShowPage('workshop')
    end
end

local function openCreateOrder()
    openWorkshopOrders()
    local orders = OldKraken.WorkshopOrders
    if orders and type(orders.OpenCreateForm) == 'function' then
        orders:OpenCreateForm()
    end
end

local function openStatics(staticId)
    local statics = OldKraken.GuildStatics
    if statics and type(statics.Show) == 'function' then
        statics:Show(staticId)
    elseif OldKraken.UIHub and type(OldKraken.UIHub.ShowPage) == 'function' then
        OldKraken.UIHub:ShowPage('statics')
    end
end

local function openRosterList()
    local roster = OldKraken.GuildRoster
    if roster and type(roster.ShowListReadOnly) == 'function' then
        roster:ShowListReadOnly()
    elseif OldKraken.UIHub and type(OldKraken.UIHub.ShowPage) == 'function' then
        OldKraken.UIHub:ShowPage('roster')
    end
end

local function openRosterStats()
    local roster = OldKraken.GuildRoster
    if roster and type(roster.ShowStats) == 'function' then
        roster:ShowStats()
    elseif OldKraken.UIHub and type(OldKraken.UIHub.ShowPage) == 'function' then
        OldKraken.UIHub:ShowPage('roster')
    end
end

local function openRosterHistoryReadOnly()
    local roster = OldKraken.GuildRoster
    if roster and type(roster.ShowHistoryReadOnly) == 'function' then
        roster:ShowHistoryReadOnly()
    elseif OldKraken.UIHub and type(OldKraken.UIHub.ShowPage) == 'function' then
        OldKraken.UIHub:ShowPage('roster')
    end
end

-- Formatting helpers.
local function formatEventTime(ts)
    if type(ts) ~= 'number' or ts <= 0 then return '' end
    if type(date) == 'function' then
        local ok, formatted = pcall(date, '%d.%m %H:%M', ts)
        if ok and type(formatted) == 'string' then return formatted end
    end
    return tostring(ts)
end

local function formatRoles(roles)
    if type(roles) ~= 'table' then return '' end
    local out = {}
    if roles.tank then out[#out + 1] = T('Т') end
    if roles.healer then out[#out + 1] = T('Х') end
    if roles.dps then out[#out + 1] = 'DPS' end
    return table.concat(out, '/')
end

local function formatMoney(gold, silver)
    local g = tonumber(gold) or 0
    local s = tonumber(silver) or 0
    if g > 0 and s > 0 then return string.format('%d%s %d%s', g, T('з'), s, T('с')) end
    if g > 0 then return string.format('%d%s', g, T('з')) end
    if s > 0 then return string.format('%d%s', s, T('с')) end
    return T('Без нагороди')
end

local function formatHistoryEntry(entry)
    if type(entry) ~= 'table' then return '', getColor('mutedText') end
    local et = entry.eventType or ''
    local label = T(HISTORY_LABELS[et] or et)
    local col = HISTORY_COLORS[et] or getColor('mutedText')
    local p1 = tostring(entry.player1 or '')
    local p2 = tostring(entry.player2 or '')
    local rank = tostring(entry.rank or '')
    local text
    if et == 'promote' or et == 'demote' then
        if rank ~= '' then
            text = string.format('%s: %s > %s', label, p2 ~= '' and p2 or p1, rank)
        else
            text = string.format('%s: %s', label, p2 ~= '' and p2 or p1)
        end
    elseif et == 'invite' or et == 'remove' then
        if p2 ~= '' then
            text = string.format('%s: %s (%s)', label, p2, p1)
        else
            text = string.format('%s: %s', label, p1)
        end
    else
        text = string.format('%s: %s', label, p1)
    end
    return text, col
end

local function formatHistoryTime(entry)
    local ts = tonumber(entry and (entry.approxTs or entry.seenAt))
    if not ts or ts <= 0 or type(date) ~= 'function' then return '' end
    local ok, formatted = pcall(date, '%d.%m %H:%M', ts)
    if ok and type(formatted) == 'string' then return formatted end
    return ''
end

local function formatStaticSchedule(s)
    local parts = {}
    if type(s.days) == 'table' and #s.days > 0 then
        local days = {}
        for _, d in ipairs(s.days) do days[#days + 1] = T(d) end
        parts[#parts + 1] = table.concat(days, ', ')
    end
    if type(s.timeStart) == 'string' and s.timeStart ~= '' then
        if type(s.timeEnd) == 'string' and s.timeEnd ~= '' then
            parts[#parts + 1] = s.timeStart .. '–' .. s.timeEnd
        else
            parts[#parts + 1] = s.timeStart
        end
    end
    return table.concat(parts, ' · ')
end

-- Pure read-only snapshot collector (zero network, zero DB mutation).
local function collectSnapshot()
    local finder = OldKraken.GroupFinder
    local groupSummary
    if finder and type(finder.GetPulseSummaryCached) == 'function' then
        groupSummary = finder:GetPulseSummaryCached(3, 2)
    end
    if type(groupSummary) ~= 'table' then
        groupSummary = { groupsCount = 0, lfgCount = 0, groups = {}, lfg = {} }
    end
    local hasOwnLfg = finder and finder.identity and type(finder.lfgCards) == 'table' and finder.lfgCards[finder.identity] ~= nil

    local events = OldKraken.GuildEvents
    local eventsCount, upcomingEvents = 0, {}
    if events and type(events.GetUpcomingCached) == 'function' then
        eventsCount, upcomingEvents = events:GetUpcomingCached(3)
    end
    eventsCount = tonumber(eventsCount) or 0
    if type(upcomingEvents) ~= 'table' then upcomingEvents = {} end

    local orders = OldKraken.WorkshopOrders
    local openOrdersCount, availableOrdersCount, openOrders = 0, 0, {}
    if orders and type(orders.GetOpenCountsCached) == 'function' then
        openOrdersCount, availableOrdersCount, openOrders = orders:GetOpenCountsCached(4)
    end
    openOrdersCount = tonumber(openOrdersCount) or 0
    availableOrdersCount = tonumber(availableOrdersCount) or 0
    if type(openOrders) ~= 'table' then openOrders = {} end

    local staticsMod = OldKraken.GuildStatics
    local staticsList = {}
    if staticsMod and type(staticsMod.ListStaticsCached) == 'function' then
        staticsList = staticsMod:ListStaticsCached()
    end
    if type(staticsList) ~= 'table' then staticsList = {} end

    local roster = OldKraken.GuildRoster
    local onlineCount, totalCount, onlineMembers = 0, 0, {}
    if roster and type(roster.GetOnlineMembersCached) == 'function' then
        onlineCount, totalCount, onlineMembers = roster:GetOnlineMembersCached(8)
    end
    onlineCount = tonumber(onlineCount) or 0
    totalCount = tonumber(totalCount) or 0
    if type(onlineMembers) ~= 'table' then onlineMembers = {} end

    local onlineStats = nil
    if roster and type(roster.GetStatistics) == 'function' then
        onlineStats = roster:GetStatistics('online')
    end

    local historyEntries = {}
    local history = OldKraken.GuildRosterHistory
    if history and type(history.GetEntriesCached) == 'function' then
        local allEntries = history:GetEntriesCached()
        if type(allEntries) == 'table' then
            local n = #allEntries
            for i = n, 1, -1 do
                local entry = allEntries[i]
                if type(entry) == 'table' and entry.eventType ~= 'invite' then
                    historyEntries[#historyEntries + 1] = entry
                    if #historyEntries >= 15 then break end
                end
            end
        end
    end

    local groupsCount = tonumber(groupSummary.groupsCount) or 0
    local lfgCount = tonumber(groupSummary.lfgCount) or 0
    if Pulse._demoMode == 'quiet' then
        groupsCount, lfgCount = 0, 0
        groupSummary = { groupsCount = 0, lfgCount = 0, groups = {}, lfg = {} }
        eventsCount, upcomingEvents = 0, {}
        openOrdersCount, availableOrdersCount, openOrders = 0, 0, {}
    end
    local isQuiet = (groupsCount == 0 and lfgCount == 0 and openOrdersCount == 0 and eventsCount == 0)

    return {
        mode = isQuiet and 'quiet' or 'active',
        isQuiet = isQuiet,
        hasOwnLfg = hasOwnLfg == true,
        groupsCount = groupsCount,
        lfgCount = lfgCount,
        groups = type(groupSummary.groups) == 'table' and groupSummary.groups or {},
        lfg = type(groupSummary.lfg) == 'table' and groupSummary.lfg or {},
        eventsCount = eventsCount,
        events = upcomingEvents,
        openOrdersCount = openOrdersCount,
        availableOrdersCount = availableOrdersCount,
        orders = openOrders,
        statics = staticsList,
        onlineCount = onlineCount,
        totalCount = totalCount,
        onlineMembers = onlineMembers,
        onlineStats = onlineStats,
        historyEntries = historyEntries,
    }
end

local function renderStaticsRows(rows, emptyLabel, list, maxCount)
    local staticsMod = OldKraken.GuildStatics
    local shown = math.min(#list, maxCount)
    setShown(emptyLabel, shown == 0)
    for i = 1, #rows do
        local row = rows[i]
        local s = list[i]
        if i <= shown and s then
            local mainCount, reserveCount = 0, 0
            if staticsMod and type(staticsMod.GetRosterCounts) == 'function' then
                mainCount, reserveCount = staticsMod:GetRosterCounts(s)
            elseif type(s.roster) == 'table' then
                for _, m in ipairs(s.roster) do
                    if m.reserve then reserveCount = reserveCount + 1 else mainCount = mainCount + 1 end
                end
            end
            row.staticId = s.id
            row.title:SetText(tostring(s.name or ''))
            local sched = formatStaticSchedule(s)
            row.sub:SetText(sched ~= '' and sched or tostring(s.style or ''))
            local size = tonumber(s.size) or 0
            local countStr = size > 0 and string.format('%d/%d', mainCount, size) or tostring(mainCount)
            if reserveCount > 0 then countStr = countStr .. string.format(' (+%d)', reserveCount) end
            row.count:SetText(countStr)
            if s.open then
                local online = getColor('online')
                row.badge:SetTextColor(online[1], online[2], online[3])
                row.badge:SetText(T('Набір'))
            else
                local muted = getColor('mutedText')
                row.badge:SetTextColor(muted[1], muted[2], muted[3])
                row.badge:SetText(T('Повний'))
            end
            row:Show()
        else
            row.staticId = nil
            row:Hide()
        end
    end
end

local function sortedTopClasses(stats, limit)
    if type(stats) ~= 'table' or type(stats.classes) ~= 'table' then return {} end
    local nonZero = {}
    for _, c in ipairs(stats.classes) do
        if (tonumber(c.count) or 0) > 0 then
            nonZero[#nonZero + 1] = c
        end
    end
    table.sort(nonZero, function(a, b)
        if (a.count or 0) ~= (b.count or 0) then return (a.count or 0) > (b.count or 0) end
        return tostring(a.name or '') < tostring(b.name or '')
    end)
    local out = {}
    for i = 1, math.min(#nonZero, limit) do out[i] = nonZero[i] end
    return out
end

local function renderOrdersCard(ordersCard, openOrdersCount, availableOrdersCount, openOrders)
    if not ordersCard then return end
    ordersCard.title:SetText(string.format('%s (%d)', T('Замовлення майстерні'), openOrdersCount))
    if availableOrdersCount > 0 then
        local onlineCol = getColor('online')
        local hex = string.format('%02x%02x%02x', math.floor(onlineCol[1] * 255), math.floor(onlineCol[2] * 255), math.floor(onlineCol[3] * 255))
        ordersCard.meta:SetText(string.format(T('|cff%sможу: %d|r'), hex, availableOrdersCount))
    else
        ordersCard.meta:SetText('')
    end
    local oCount = math.min(#openOrders, #ordersCard.rows)
    setShown(ordersCard.empty, oCount == 0)
    for i = 1, #ordersCard.rows do
        local row = ordersCard.rows[i]
        local o = openOrders[i]
        if i <= oCount and o then
            local isAssigned = o.status == 'assigned'
            local onlineCol = getColor('online')
            local goldCol = getColor('brandGold')
            local dotCol = isAssigned and {0.48, 0.62, 0.96} or (o.canCraft and onlineCol or goldCol)
            row.dot:SetColorTexture(dotCol[1], dotCol[2], dotCol[3], 1)
            local qty = (tonumber(o.quantity) or 1) > 1 and (' ×' .. tostring(o.quantity)) or ''
            row.item:SetText(tostring(o.item or '') .. qty)
            row.prof:SetText(tostring(o.professionName or ''))
            local hasReward = (tonumber(o.reward) or 0) > 0 or (tonumber(o.rewardSilver) or 0) > 0
            if isAssigned then
                row.reward:SetText(T('У роботі'))
                row.reward:SetTextColor(0.56, 0.70, 0.98)
            elseif o.canCraft then
                row.reward:SetText(T('Можу взяти'))
                row.reward:SetTextColor(onlineCol[1], onlineCol[2], onlineCol[3])
            elseif hasReward then
                row.reward:SetText(formatMoney(o.reward, o.rewardSilver))
                row.reward:SetTextColor(goldCol[1], goldCol[2], goldCol[3])
            else
                row.reward:SetText(T('Шукає майстра'))
                row.reward:SetTextColor(goldCol[1], goldCol[2], goldCol[3])
            end
            row:Show()
        else
            row:Hide()
        end
    end

    if ordersCard.link and ordersCard.link.label then
        local hiddenOrders = math.max(0, openOrdersCount - #ordersCard.rows)
        if hiddenOrders > 0 then
            ordersCard.link.label:SetText(string.format('%s (+%d) >', T('Майстерня'), hiddenOrders))
        else
            ordersCard.link.label:SetText(T('Майстерня >'))
        end
    end
end

local function renderActive(snap)
    local groupsCard = ui.activeGroupsCard
    local ordersCard = ui.activeOrdersCard
    local groupsStrip = ui.activeGroupsStrip
    local ordersStrip = ui.activeOrdersStrip
    local histCard = ui.activeHistoryCard
    local groupsEmpty = (snap.groupsCount == 0 and snap.lfgCount == 0)
    local ordersEmpty = (snap.openOrdersCount == 0)

    if groupsStrip and ordersStrip and histCard then
        setShown(groupsCard, not groupsEmpty)
        setShown(groupsStrip, groupsEmpty)
        setShown(ordersCard, not ordersEmpty)
        setShown(ordersStrip, ordersEmpty)

        local y = 0
        if groupsEmpty then
            groupsStrip:ClearAllPoints()
            groupsStrip:SetPoint('TOPLEFT', ui.activeContainer, 'TOPLEFT', 0, y)
            if groupsStrip.meta then groupsStrip.meta:SetText(string.format(T('%d гр. · %d LFG'), snap.groupsCount, snap.lfgCount)) end
            y = y - 52
        else
            groupsCard:ClearAllPoints()
            groupsCard:SetPoint('TOPLEFT', ui.activeContainer, 'TOPLEFT', 0, y)
            y = y - 296
        end

        if ordersEmpty then
            ordersStrip:ClearAllPoints()
            ordersStrip:SetPoint('TOPLEFT', ui.activeContainer, 'TOPLEFT', 0, y)
            if ordersStrip.meta then ordersStrip.meta:SetText(string.format('(%d)', snap.openOrdersCount)) end
            y = y - 52
        else
            ordersCard:ClearAllPoints()
            ordersCard:SetPoint('TOPLEFT', ui.activeContainer, 'TOPLEFT', 0, y)
            y = y - 260
        end

        if groupsEmpty or ordersEmpty then
            local histH = 552 + y
            local maxHistRows = math.max(0, math.floor((histH - 46) / 26))
            maxHistRows = math.min(maxHistRows, #histCard.rows)
            histCard:ClearAllPoints()
            histCard:SetPoint('TOPLEFT', ui.activeContainer, 'TOPLEFT', 0, y)
            histCard:SetSize(COL_W, histH)
            local hCount = math.min(#snap.historyEntries, maxHistRows)
            setShown(histCard.empty, hCount == 0)
            for i = 1, #histCard.rows do
                local row = histCard.rows[i]
                local entry = snap.historyEntries[i]
                if i <= hCount and entry then
                    local text, col = formatHistoryEntry(entry)
                    row.dot:SetColorTexture(col[1], col[2], col[3], 1)
                    row.text:SetText(text)
                    if row.time then row.time:SetText(formatHistoryTime(entry)) end
                    row:Show()
                else
                    row:Hide()
                end
            end
            histCard:Show()
        else
            histCard:Hide()
        end
    end

    groupsCard.meta:SetText('')
    if groupsCard.groupsLink then
        local glText = snap.groupsCount > 0 and string.format('%s (%d) >', T('Усі групи'), snap.groupsCount) or (T('Усі групи') .. ' >')
        if groupsCard.groupsLink.label and type(groupsCard.groupsLink.label.SetText) == 'function' then
            groupsCard.groupsLink.label:SetText(glText)
        elseif type(groupsCard.groupsLink.SetText) == 'function' then
            groupsCard.groupsLink:SetText(glText)
        end
    end
    if groupsCard.lfgHeader then
        groupsCard.lfgHeader:SetText(string.format('%s (%d)', T('ШУКАЮТЬ ГРУПУ'), snap.lfgCount))
    end
    if groupsCard.lfgLink and groupsCard.lfgLink.label then
        local hiddenLfg = math.max(0, snap.lfgCount - #groupsCard.lfgRows)
        if hiddenLfg > 0 then
            groupsCard.lfgLink.label:SetText(string.format('%s (+%d) >', T('Дошка'), hiddenLfg))
        else
            groupsCard.lfgLink.label:SetText(T('Дошка >'))
        end
    end
    local gCount = math.min(#snap.groups, #groupsCard.groupRows)
    setShown(groupsCard.groupEmpty, gCount == 0)
    for i = 1, #groupsCard.groupRows do
        local row = groupsCard.groupRows[i]
        local g = snap.groups[i]
        if i <= gCount and g then
            row.title:SetText(tostring(g.title or ''))
            local lvl = string.format('%d–%d', tonumber(g.minLevel) or 1, tonumber(g.maxLevel) or 60)
            local ownerName = tostring(g.owner or '')
            if g.classFile and g.classFile ~= '' then
                ownerName = '|c' .. classHex(g.classFile) .. ownerName .. '|r'
            end
            row.sub:SetText(string.format('%s · %s', lvl, ownerName))
            row.count:SetText(string.format('%d/%d', tonumber(g.members) or 0, tonumber(g.maxSize) or 0))
            row:Show()
        else
            row:Hide()
        end
    end

    local lCount = math.min(#snap.lfg, #groupsCard.lfgRows)
    setShown(groupsCard.lfgEmpty, lCount == 0)
    for i = 1, #groupsCard.lfgRows do
        local row = groupsCard.lfgRows[i]
        local card = snap.lfg[i]
        if i <= lCount and card then
            local nameColor = '|c' .. classHex(card.classFile) .. tostring(card.owner or '') .. '|r'
            local lvl = (tonumber(card.level) or 0) > 0 and (' |cff9eaab8(' .. tostring(card.level) .. ')|r') or ''
            row.name:SetText(nameColor .. lvl)
            local rText = formatRoles(card.roles)
            if row.roles then row.roles:SetText(rText) end
            if row.roleSlots then
                local roleIconIndex = {tank = 0, healer = 1, dps = 2, flex = 3}
                local mediaBase = 'Interface\\AddOns\\' .. (OldKraken.name or 'OldKraken') .. '\\Media\\'
                local activeRoles = {}
                if type(card.roles) == 'table' then
                    if card.roles.tank then activeRoles[#activeRoles + 1] = {key = 'tank', r = 0.40, g = 0.70, b = 1.00} end
                    if card.roles.healer then activeRoles[#activeRoles + 1] = {key = 'healer', r = 0.41, g = 0.86, b = 0.55} end
                    if card.roles.dps then activeRoles[#activeRoles + 1] = {key = 'dps', r = 1.00, g = 0.48, b = 0.43} end
                end
                local n = #activeRoles
                for idx = 1, #row.roleSlots do
                    local slot = row.roleSlots[idx]
                    local info = activeRoles[n - idx + 1]
                    if info then
                        local rIdx = roleIconIndex[info.key] or 3
                        slot.fill:SetVertexColor(info.r * 0.22, info.g * 0.22, info.b * 0.22, 0.96)
                        slot.border:SetVertexColor(info.r, info.g, info.b, 0.88)
                        slot.icon:SetTexture(mediaBase .. 'RoleIcons.tga')
                        slot.icon:SetTexCoord(rIdx / 4, (rIdx + 1) / 4, 0, 1)
                        slot.icon:SetVertexColor(0.95, 0.96, 0.98, 1)
                        slot:Show()
                    else
                        slot:Hide()
                    end
                end
                if row.dungeons and row.roleSlots[1] then
                    row.dungeons:ClearAllPoints()
                    row.dungeons:SetPoint('LEFT', row.name, 'RIGHT', 8, 0)
                    local rightAnchor = n > 0 and row.roleSlots[math.min(n, #row.roleSlots)] or row
                    row.dungeons:SetPoint('RIGHT', rightAnchor, n > 0 and 'LEFT' or 'RIGHT', -8, 0)
                end
            end
            local dText = tostring(card.firstDungeonLabel or '')
            if (tonumber(card.dungeonCount) or 0) > 1 then
                dText = dText .. ' +' .. tostring(card.dungeonCount - 1)
            end
            row.dungeons:SetText(dText)
            row:Show()
        else
            row:Hide()
        end
    end

    renderOrdersCard(ordersCard, snap.openOrdersCount, snap.availableOrdersCount, snap.orders)

    local eventsCard = ui.activeEventsCard
    eventsCard.title:SetText(string.format('%s (%d)', T('Найближчі івенти'), snap.eventsCount))
    eventsCard.meta:SetText('')
    if eventsCard.link and eventsCard.link.label then
        local hiddenEvents = math.max(0, snap.eventsCount - #eventsCard.rows)
        if hiddenEvents > 0 then
            eventsCard.link.label:SetText(string.format('%s (+%d) >', T('Календар'), hiddenEvents))
        else
            eventsCard.link.label:SetText(T('Календар >'))
        end
    end
    local eCount = math.min(#snap.events, #eventsCard.rows)
    setShown(eventsCard.empty, eCount == 0)
    for i = 1, #eventsCard.rows do
        local row = eventsCard.rows[i]
        local e = snap.events[i]
        if i <= eCount and e then
            row.eventKey = e.key
            row.time:SetText(formatEventTime(e.when))
            local title = tostring(e.title or '')
            if e.relayed then title = title .. ' |cff9aa5b1(' .. T('релей') .. ')|r' end
            row.title:SetText(title)
            row.count:SetText(string.format('%d/%d', tonumber(e.accepted) or 0, tonumber(e.size) or 0))
            row:Show()
        else
            row.eventKey = nil
            row:Hide()
        end
    end

    local staticsCard = ui.activeStaticsCard
    staticsCard.title:SetText(string.format('%s (%d)', T('Статики гільдії'), #snap.statics))
    staticsCard.meta:SetText('')
    if staticsCard.link and staticsCard.link.label then
        local hiddenStatics = math.max(0, #snap.statics - #staticsCard.rows)
        if hiddenStatics > 0 then
            staticsCard.link.label:SetText(string.format('%s (+%d) >', T('Статики'), hiddenStatics))
        else
            staticsCard.link.label:SetText(T('Статики >'))
        end
    end
    renderStaticsRows(staticsCard.rows, staticsCard.empty, snap.statics, #staticsCard.rows)

    local rosterCard = ui.activeRosterCard
    rosterCard.meta:SetText('')
    local topClasses = sortedTopClasses(snap.onlineStats, #rosterCard.chips)
    setShown(rosterCard.empty, #topClasses == 0 and snap.onlineCount == 0)
    for i = 1, #rosterCard.chips do
        local chip = rosterCard.chips[i]
        local c = topClasses[i]
        if c then
            local r, g, b = classRGB(c.token)
            chip.swatch:SetColorTexture(r, g, b, 1)
            chip.label:SetText(string.format('%s: %d', tostring(c.name or c.token), tonumber(c.count) or 0))
            chip:Show()
        else
            chip:Hide()
        end
    end
    local lvl60Online, lvl60Total = nil, nil
    if type(snap.onlineStats) == 'table' and type(snap.onlineStats.levels) == 'table' then
        for _, b in ipairs(snap.onlineStats.levels) do
            if b.key == '60' then lvl60Online = tonumber(b.count) or 0 break end
        end
    end
    local rosterMod = OldKraken.GuildRoster
    if lvl60Online ~= nil and rosterMod and type(rosterMod.GetStatistics) == 'function' then
        local allStats = rosterMod:GetStatistics('all')
        if type(allStats) == 'table' and type(allStats.levels) == 'table' then
            for _, b in ipairs(allStats.levels) do
                if b.key == '60' then lvl60Total = tonumber(b.count) or 0 break end
            end
        end
    end
    if lvl60Online ~= nil then
        if lvl60Total ~= nil and lvl60Total > 0 then
            rosterCard.footerText:SetText(string.format(T('60 рівень: %d онлайн · %d усього'), lvl60Online, lvl60Total))
        else
            rosterCard.footerText:SetText(string.format(T('60 рівень: %d онлайн'), lvl60Online))
        end
    else
        rosterCard.footerText:SetText(string.format(T('Завантажено у ростері: %d'), snap.totalCount))
    end
end

local function renderQuiet(snap)
    ui.quietGroupsMeta:SetText(string.format(T('Активних груп: %d · Записів LFG: %d'), snap.groupsCount, snap.lfgCount))
    ui.quietEventsMeta:SetText(string.format(T('Найближчих івентів: %d'), snap.eventsCount))
    ui.quietOrdersMeta:SetText(string.format(T('Відкритих замовлень: %d'), snap.openOrdersCount))

    local staticsCard = ui.quietStaticsCard
    staticsCard.title:SetText(string.format('%s (%d)', T('Статики гільдії'), #snap.statics))
    staticsCard.meta:SetText('')
    if staticsCard.link and staticsCard.link.label then
        local hiddenStatics = math.max(0, #snap.statics - #staticsCard.rows)
        if hiddenStatics > 0 then
            staticsCard.link.label:SetText(string.format('%s (+%d) >', T('Статики'), hiddenStatics))
        else
            staticsCard.link.label:SetText(T('Статики >'))
        end
    end
    renderStaticsRows(staticsCard.rows, staticsCard.empty, snap.statics, #staticsCard.rows)

    local histCard = ui.quietHistoryCard
    local hCount = math.min(#snap.historyEntries, #histCard.rows)
    setShown(histCard.empty, hCount == 0)
    for i = 1, #histCard.rows do
        local row = histCard.rows[i]
        local entry = snap.historyEntries[i]
        if i <= hCount and entry then
            local text, col = formatHistoryEntry(entry)
            row.dot:SetColorTexture(col[1], col[2], col[3], 1)
            row.text:SetText(text)
            if row.time then row.time:SetText(formatHistoryTime(entry)) end
            row:Show()
        else
            row:Hide()
        end
    end

    local onlineCard = ui.quietOnlineCard
    onlineCard.meta:SetText('')
    local topClasses = sortedTopClasses(snap.onlineStats, #onlineCard.classChips)
    for i = 1, #onlineCard.classChips do
        local chip = onlineCard.classChips[i]
        local c = topClasses[i]
        if c then
            local r, g, b = classRGB(c.token)
            chip.swatch:SetColorTexture(r, g, b, 1)
            chip.label:SetText(string.format('%s %d', tostring(c.name or c.token), tonumber(c.count) or 0))
            chip:Show()
        else
            chip:Hide()
        end
    end

    local mCount = math.min(#snap.onlineMembers, #onlineCard.rows)
    setShown(onlineCard.empty, mCount == 0)
    for i = 1, #onlineCard.rows do
        local row = onlineCard.rows[i]
        local m = snap.onlineMembers[i]
        if i <= mCount and m then
            row.level:SetText((tonumber(m.level) or 0) > 0 and tostring(m.level) or '')
            local r, g, b = classRGB(m.classFile)
            row.name:SetTextColor(r, g, b)
            row.name:SetText(tostring(m.name or ''))
            row.zone:SetText(tostring(m.zone or m.rank or ''))
            row:Show()
        else
            row:Hide()
        end
    end
end

function Pulse:Refresh()
    local snap = collectSnapshot()
    lastSnapshot = snap
    lastMode = snap.mode
    if not pageFrame then return snap end

    if ui.onlineChip then
        local onlineCol = getColor('online')
        local hex = string.format('%02x%02x%02x', math.floor(onlineCol[1] * 255), math.floor(onlineCol[2] * 255), math.floor(onlineCol[3] * 255))
        ui.onlineChip:SetText(string.format(T('Онлайн |cff%s%d|r / %d'), hex, snap.onlineCount, snap.totalCount))
    elseif ui.onlineText then
        ui.onlineText:SetText(string.format(T('Онлайн: %d / %d'), snap.onlineCount, snap.totalCount))
    end
    ui.lfgButton:SetText(snap.hasOwnLfg and T('Редагувати LFG') or T('+ Запис в LFG'))

    setShown(ui.activeContainer, not snap.isQuiet)
    setShown(ui.quietContainer, snap.isQuiet)
    if snap.isQuiet then
        renderQuiet(snap)
    else
        renderActive(snap)
    end
    return snap
end

function Pulse:GetSnapshot()
    return collectSnapshot()
end

function Pulse:IsQuietMode()
    local snap = collectSnapshot()
    return snap.isQuiet == true
end

function Pulse:GetLastState()
    return lastMode, lastSnapshot
end

function Pulse:HandleCommand(command)
    if type(command) ~= 'string' then return false end
    local sub = command:match('^pulse%s*(.*)$')
    if not sub then return false end
    sub = (sub:gsub('^%s+', ''):gsub('%s+$', ''))
    if sub == 'quiet' or sub == 'empty' then
        self._demoMode = 'quiet'
        if OldKraken.Print then OldKraken:Print('Демо-режим Pulse: quiet (тихий)') end
    elseif sub == 'auto' or sub == 'off' or sub == 'reset' then
        self._demoMode = nil
        if OldKraken.Print then OldKraken:Print('Демо-режим Pulse: auto') end
    else
        local mode = self._demoMode or 'auto'
        if OldKraken.Print then OldKraken:Print('Pulse: |cffe0b052' .. mode .. '|r — |cff8ccfff/okr pulse|r |cffb0baca<quiet, auto>|r') end
        return true
    end
    self:Refresh()
    return true
end

local function onDataEvent()
    if pageFrame and pageFrame:IsShown() then
        Pulse:Refresh()
    end
end

local function onOrderItemDataEvent()
    if not (pageFrame and pageFrame:IsShown()) then return end
    if not (lastSnapshot and not lastSnapshot.isQuiet and (lastSnapshot.openOrdersCount or 0) > 0) then return end
    local ordersCard = ui.activeOrdersCard
    local orders = OldKraken.WorkshopOrders
    if not (ordersCard and orders and type(orders.GetOpenCountsCached) == 'function') then return end
    local openOrdersCount, availableOrdersCount, openOrders = orders:GetOpenCountsCached(#ordersCard.rows)
    openOrdersCount = tonumber(openOrdersCount) or 0
    availableOrdersCount = tonumber(availableOrdersCount) or 0
    if type(openOrders) ~= 'table' then openOrders = {} end
    if openOrdersCount ~= lastSnapshot.openOrdersCount then
        Pulse:Refresh()
        return
    end
    lastSnapshot.availableOrdersCount = availableOrdersCount
    lastSnapshot.orders = openOrders
    renderOrdersCard(ordersCard, openOrdersCount, availableOrdersCount, openOrders)
end

local function buildActiveView(parent)
    local container = CreateFrame('Frame', nil, parent)
    container:SetPoint('TOPLEFT', parent, 'TOPLEFT', 0, -50)
    container:SetSize(PAGE_WIDTH, 552)

    local gold = getColor('brandGold')
    local text = getColor('text')
    local muted = getColor('mutedText')

    -- Left Top: Групи та LFG (y = 0, h = 288)
    local groupsCard = makePanel(container, 0, 0, COL_W, 288)
    makeCardHeader(groupsCard, T('Групи та LFG'), T('Усі групи >'), 108, function() openGroups('all') end)
    groupsCard.groupsLink = groupsCard.link

    groupsCard.groupRows = {}
    for i = 1, 3 do
        local row = makeRowButton(groupsCard, 8, -38 - (i - 1) * 48, COL_W - 16, 44)
        row.title = makeLabel(row, 12, true, text)
        row.title:SetPoint('TOPLEFT', row, 'TOPLEFT', 8, -5)
        row.title:SetWidth(COL_W - 86)
        row.title:SetJustifyH('LEFT')
        row.sub = makeLabel(row, 11, false, muted)
        row.sub:SetPoint('TOPLEFT', row, 'TOPLEFT', 8, -23)
        row.sub:SetWidth(COL_W - 86)
        row.sub:SetJustifyH('LEFT')
        if OldKraken.UIStyle and type(OldKraken.UIStyle.Chip) == 'function' then
            local countChip = OldKraken.UIStyle.Chip(row, '', {width = 56, height = 22, center = true, rounded = true})
            countChip:SetPoint('RIGHT', row, 'RIGHT', -8, 0)
            countChip:EnableMouse(false)
            if type(countChip.edge) == 'table' and countChip.edge.SetAlpha then countChip.edge:SetAlpha(0.35) end
            row.count = countChip
        else
            local countPill = makePillBadge(row, 54, 22)
            countPill:SetPoint('RIGHT', row, 'RIGHT', -8, 0)
            row.count = makeLabel(countPill, 11, true, gold)
            row.count:SetPoint('CENTER', countPill, 'CENTER', 0, 0)
            row.count:SetJustifyH('CENTER')
        end
        row:SetScript('OnClick', function() openGroups('all') end)
        groupsCard.groupRows[i] = row
    end
    groupsCard.groupEmpty = makeLabel(groupsCard, 12, false, muted)
    groupsCard.groupEmpty:SetPoint('TOPLEFT', groupsCard, 'TOPLEFT', 16, -52)
    groupsCard.groupEmpty:SetText(T('Немає відкритих груп'))
    groupsCard.groupEmpty:Hide()

    makeDivider(groupsCard, -186, 12)
    local lfgHeader = makeLabel(groupsCard, 11, true, gold)
    lfgHeader:SetPoint('TOPLEFT', groupsCard, 'TOPLEFT', 12, -196)
    lfgHeader:SetText(string.format('%s (%d)', T('ШУКАЮТЬ ГРУПУ'), 0))
    groupsCard.lfgHeader = lfgHeader
    local lfgLink = makeLinkButton(groupsCard, T('Дошка >'), 108, function() openGroups('lfg') end)
    lfgLink:SetPoint('RIGHT', groupsCard, 'TOPRIGHT', -10, -201)
    groupsCard.lfgLink = lfgLink

    groupsCard.lfgRows = {}
    for i = 1, 2 do
        local row = makeRowButton(groupsCard, 8, -216 - (i - 1) * 32, COL_W - 16, 28)
        row.name = makeLabel(row, 12, false, text)
        row.name:SetPoint('LEFT', row, 'LEFT', 8, 0)
        row.name:SetJustifyH('LEFT')
        local mediaBase = 'Interface\\AddOns\\' .. (OldKraken.name or 'OldKraken') .. '\\Media\\'
        row.roleSlots = {}
        for sIdx = 1, 3 do
            local slot = CreateFrame('Frame', nil, row)
            slot:SetSize(20, 20)
            slot:SetPoint('RIGHT', row, 'RIGHT', -8 - (sIdx - 1) * 24, 0)
            slot.fill = slot:CreateTexture(nil, 'BACKGROUND')
            slot.fill:SetAllPoints(slot)
            slot.fill:SetTexture(mediaBase .. 'PillFill.tga')
            slot.border = slot:CreateTexture(nil, 'BORDER')
            slot.border:SetAllPoints(slot)
            slot.border:SetTexture(mediaBase .. 'PillRing.tga')
            slot.icon = slot:CreateTexture(nil, 'OVERLAY')
            slot.icon:SetSize(12, 12)
            slot.icon:SetPoint('CENTER', slot, 'CENTER', 0, 0)
            slot:Hide()
            row.roleSlots[sIdx] = slot
        end
        row.roles = makeLabel(row, 10, false, gold)
        row.roles:Hide()
        row.dungeons = makeLabel(row, 11, false, muted)
        row.dungeons:SetPoint('LEFT', row.name, 'RIGHT', 8, 0)
        row.dungeons:SetPoint('RIGHT', row.roleSlots[1], 'LEFT', -8, 0)
        row.dungeons:SetJustifyH('LEFT')
        row:SetScript('OnClick', function() openGroups('lfg') end)
        groupsCard.lfgRows[i] = row
    end
    groupsCard.lfgEmpty = makeLabel(groupsCard, 12, false, muted)
    groupsCard.lfgEmpty:SetPoint('TOPLEFT', groupsCard, 'TOPLEFT', 16, -224)
    groupsCard.lfgEmpty:SetText(T('Немає активних записів LFG'))
    groupsCard.lfgEmpty:Hide()
    ui.activeGroupsCard = groupsCard

    -- Left Bottom: Замовлення майстерні (y = -300, h = 252)
    local ordersCard = makePanel(container, 0, -300, COL_W, 252)
    makeCardHeader(ordersCard, T('Замовлення майстерні'), T('Майстерня >'), 128, openWorkshopOrders)
    ordersCard.rows = {}
    for i = 1, 4 do
        local row = makeRowButton(ordersCard, 8, -40 - (i - 1) * 38, COL_W - 16, 34)
        row.dot = makeDot(row, 6, gold)
        row.dot:SetPoint('LEFT', row, 'LEFT', 8, 0)
        row.item = makeLabel(row, 12, false, text)
        row.item:SetPoint('TOPLEFT', row, 'TOPLEFT', 20, -4)
        row.item:SetWidth(COL_W - 16 - 20 - 112 - 12)
        row.item:SetJustifyH('LEFT')
        row.prof = makeLabel(row, 10, false, muted)
        row.prof:SetPoint('TOPLEFT', row, 'TOPLEFT', 20, -19)
        row.prof:SetWidth(COL_W - 16 - 20 - 112 - 12)
        row.prof:SetJustifyH('LEFT')
        if OldKraken.UIStyle and type(OldKraken.UIStyle.Chip) == 'function' then
            local rewardChip = OldKraken.UIStyle.Chip(row, '', {width = 108, height = 22, center = true, rounded = true})
            rewardChip:SetPoint('RIGHT', row, 'RIGHT', -8, 0)
            rewardChip:EnableMouse(false)
            if type(rewardChip.edge) == 'table' and rewardChip.edge.SetAlpha then rewardChip.edge:SetAlpha(0.35) end
            local rLabel = rewardChip.label or rewardChip.text
            if not rLabel then
                rLabel = makeLabel(rewardChip, 11, false, gold)
                rLabel:SetPoint('CENTER', rewardChip, 'CENTER', 0, 0)
                rLabel:SetWidth(102)
                rLabel:SetJustifyH('CENTER')
            end
            row.reward = rLabel
        else
            local rewardPill = makePillBadge(row, 106, 22)
            rewardPill:SetPoint('RIGHT', row, 'RIGHT', -8, 0)
            row.reward = makeLabel(rewardPill, 11, false, gold)
            row.reward:SetPoint('CENTER', rewardPill, 'CENTER', 0, 0)
            row.reward:SetWidth(100)
            row.reward:SetJustifyH('CENTER')
        end
        row:SetScript('OnClick', openWorkshopOrders)
        ordersCard.rows[i] = row
    end
    ordersCard.empty = makeLabel(ordersCard, 12, false, muted)
    ordersCard.empty:SetPoint('TOPLEFT', ordersCard, 'TOPLEFT', 16, -54)
    ordersCard.empty:SetText(T('Відкритих замовлень немає'))
    ordersCard.empty:Hide()
    ordersCard.createBtn = makeButton(ordersCard, T('+ Нове замовлення'), 156, 26, nil, openCreateOrder)
    ordersCard.createBtn:SetPoint('BOTTOMLEFT', ordersCard, 'BOTTOMLEFT', 12, 10)
    ui.activeOrdersCard = ordersCard

    -- Left column compact strips (shown when Groups/LFG or Workshop Orders are empty in active mode).
    local function makeCompactStrip(yPos, titleText, titleW, btnText, btnW, onBtnClick)
        local strip = makePanel(container, 0, yPos, COL_W, 44, 'buttonEdge')
        local dot = makeDot(strip, 6, muted)
        dot:SetPoint('LEFT', strip, 'LEFT', 12, 0)
        local title = makeLabel(strip, 12, true, text)
        title:SetPoint('LEFT', strip, 'LEFT', 26, 0)
        title:SetWidth(titleW)
        title:SetJustifyH('LEFT')
        title:SetText(titleText)
        local btn = makeButton(strip, btnText, btnW, 24, nil, onBtnClick)
        btn:SetPoint('RIGHT', strip, 'RIGHT', -10, 0)
        local metaX = 26 + titleW + 8
        local metaW = math.max(40, COL_W - metaX - btnW - 18)
        local meta = makeLabel(strip, 11, false, muted)
        meta:SetPoint('LEFT', strip, 'LEFT', metaX, 0)
        meta:SetWidth(metaW)
        meta:SetJustifyH('LEFT')
        strip.title = title
        strip.meta = meta
        strip.button = btn
        strip:Hide()
        return strip
    end

    ui.activeGroupsStrip = makeCompactStrip(0, T('Групи та LFG'), 96, T('+ Група'), 96, function() openGroups('create') end)
    ui.activeOrdersStrip = makeCompactStrip(-52, T('Замовлення майстерні'), 154, T('+ Нове замовлення'), 146, openCreateOrder)

    -- Left column expanded history card (shown when Groups/LFG and/or Workshop Orders collapse).
    local activeHistCard = makePanel(container, 0, -104, COL_W, 448)
    makeCardHeader(activeHistCard, T('Останні події ростера'), T('Історія >'), 80, openRosterHistoryReadOnly)
    activeHistCard.rows = {}
    for i = 1, 15 do
        local row = makeRowButton(activeHistCard, 8, -38 - (i - 1) * 26, COL_W - 16, 24)
        row.dot = makeDot(row, 6, muted)
        row.dot:SetPoint('LEFT', row, 'LEFT', 8, 0)
        row.time = makeLabel(row, 10, false, muted)
        row.time:SetPoint('RIGHT', row, 'RIGHT', -8, 0)
        row.time:SetWidth(72)
        row.time:SetJustifyH('RIGHT')
        row.text = makeLabel(row, 11, false, text)
        row.text:SetPoint('LEFT', row, 'LEFT', 22, 0)
        row.text:SetWidth(COL_W - 16 - 22 - 86)
        row.text:SetJustifyH('LEFT')
        row:SetScript('OnClick', openRosterHistoryReadOnly)
        activeHistCard.rows[i] = row
    end
    activeHistCard.empty = makeLabel(activeHistCard, 12, false, muted)
    activeHistCard.empty:SetPoint('TOPLEFT', activeHistCard, 'TOPLEFT', 16, -52)
    activeHistCard.empty:SetText(T('Немає збережених подій ростера'))
    activeHistCard.empty:Hide()
    activeHistCard:Hide()
    ui.activeHistoryCard = activeHistCard

    -- Right Top: Найближчі івенти (y = 0, h = 192)
    local eventsCard = makePanel(container, RIGHT_X, 0, COL_W, 192)
    makeCardHeader(eventsCard, T('Найближчі івенти'), T('Календар >'), 120, function() openEvents(nil) end)
    eventsCard.rows = {}
    for i = 1, 3 do
        local row = makeRowButton(eventsCard, 8, -40 - (i - 1) * 46, COL_W - 16, 42)
        row.time = makeLabel(row, 11, true, gold)
        row.time:SetPoint('TOPLEFT', row, 'TOPLEFT', 8, -5)
        row.title = makeLabel(row, 12, false, text)
        row.title:SetPoint('TOPLEFT', row, 'TOPLEFT', 8, -22)
        row.title:SetWidth(COL_W - 84)
        row.title:SetJustifyH('LEFT')
        if OldKraken.UIStyle and type(OldKraken.UIStyle.Chip) == 'function' then
            local evCountChip = OldKraken.UIStyle.Chip(row, '', {width = 56, height = 22, center = true, rounded = true})
            evCountChip:SetPoint('RIGHT', row, 'RIGHT', -8, 0)
            evCountChip:EnableMouse(false)
            if type(evCountChip.edge) == 'table' and evCountChip.edge.SetAlpha then evCountChip.edge:SetAlpha(0.35) end
            row.count = evCountChip
        else
            local evCountPill = makePillBadge(row, 54, 22)
            evCountPill:SetPoint('RIGHT', row, 'RIGHT', -8, 0)
            row.count = makeLabel(evCountPill, 11, true, text)
            row.count:SetPoint('CENTER', evCountPill, 'CENTER', 0, 0)
            row.count:SetJustifyH('CENTER')
        end
        row:SetScript('OnClick', function(self) openEvents(self.eventKey) end)
        eventsCard.rows[i] = row
    end
    eventsCard.empty = makeLabel(eventsCard, 12, false, muted)
    eventsCard.empty:SetPoint('TOPLEFT', eventsCard, 'TOPLEFT', 16, -54)
    eventsCard.empty:SetText(T('Найближчих івентів немає'))
    eventsCard.empty:Hide()
    ui.activeEventsCard = eventsCard

    -- Right Middle: Статики гільдії (y = -204, h = 152)
    local staticsCard = makePanel(container, RIGHT_X, -204, COL_W, 152)
    makeCardHeader(staticsCard, T('Статики гільдії'), T('Статики >'), 116, function() openStatics(nil) end)
    staticsCard.rows = {}
    for i = 1, 2 do
        local row = makeRowButton(staticsCard, 8, -40 - (i - 1) * 52, COL_W - 16, 48)
        row.title = makeLabel(row, 12, true, text)
        row.title:SetPoint('TOPLEFT', row, 'TOPLEFT', 8, -6)
        row.title:SetWidth(COL_W - 130)
        row.title:SetJustifyH('LEFT')
        row.sub = makeLabel(row, 11, false, muted)
        row.sub:SetPoint('TOPLEFT', row, 'TOPLEFT', 8, -26)
        row.sub:SetWidth(COL_W - 130)
        row.sub:SetJustifyH('LEFT')
        row.count = makeLabel(row, 12, true, gold)
        row.count:SetPoint('TOPRIGHT', row, 'TOPRIGHT', -8, -6)
        row.count:SetJustifyH('RIGHT')
        row.badge = makeLabel(row, 11, false, muted)
        row.badge:SetPoint('BOTTOMRIGHT', row, 'BOTTOMRIGHT', -8, 6)
        row.badge:SetJustifyH('RIGHT')
        row:SetScript('OnClick', function(self) openStatics(self.staticId) end)
        staticsCard.rows[i] = row
    end
    staticsCard.empty = makeLabel(staticsCard, 12, false, muted)
    staticsCard.empty:SetPoint('TOPLEFT', staticsCard, 'TOPLEFT', 16, -54)
    staticsCard.empty:SetText(T('Статики ще не додані'))
    staticsCard.empty:Hide()
    ui.activeStaticsCard = staticsCard

    -- Right Bottom: Онлайн-склад (Ростер) (y = -368, h = 184)
    local rosterCard = makePanel(container, RIGHT_X, -368, COL_W, 184)
    makeCardHeader(rosterCard, T('Онлайн-склад (Ростер)'), T('Статистика >'), 96, openRosterStats)
    rosterCard.chips = {}
    for i = 1, 9 do
        local col = (i - 1) % 3
        local rowIdx = math.floor((i - 1) / 3)
        local chip = makePillBadge(rosterCard, 134, 24, 0.04, 0.055, 0.085, 0.92, 0.18, 0.23, 0.32, 0.70)
        chip:SetPoint('TOPLEFT', rosterCard, 'TOPLEFT', 12 + col * 141, -44 - rowIdx * 32)
        chip.swatch = makeDot(chip, 8, gold)
        chip.swatch:SetPoint('LEFT', chip, 'LEFT', 8, 0)
        chip.label = makeLabel(chip, 11, false, text)
        chip.label:SetPoint('LEFT', chip.swatch, 'RIGHT', 6, 0)
        chip.label:SetWidth(106)
        chip.label:SetJustifyH('LEFT')
        chip:Hide()
        rosterCard.chips[i] = chip
    end
    rosterCard.empty = makeLabel(rosterCard, 12, false, muted)
    rosterCard.empty:SetPoint('TOPLEFT', rosterCard, 'TOPLEFT', 16, -50)
    rosterCard.empty:SetText(T('Немає даних про онлайн-склад'))
    rosterCard.empty:Hide()
    makeDivider(rosterCard, -148, 12)
    rosterCard.footerText = makeLabel(rosterCard, 11, false, muted)
    rosterCard.footerText:SetPoint('BOTTOMLEFT', rosterCard, 'BOTTOMLEFT', 14, 10)
    rosterCard.listLink = makeLinkButton(rosterCard, T('Ростер >'), 80, openRosterList)
    rosterCard.listLink:SetPoint('BOTTOMRIGHT', rosterCard, 'BOTTOMRIGHT', -12, 8)
    ui.activeRosterCard = rosterCard

    return container
end

local function buildQuietView(parent)
    local container = CreateFrame('Frame', nil, parent)
    container:SetPoint('TOPLEFT', parent, 'TOPLEFT', 0, -50)
    container:SetSize(PAGE_WIDTH, 552)

    local gold = getColor('brandGold')
    local text = getColor('text')
    local muted = getColor('mutedText')

    local function makeCompactRow(y, titleText)
        local row = makePanel(container, 0, y, PAGE_WIDTH, 42, 'buttonEdge')
        local dot = makeDot(row, 6, muted)
        dot:SetPoint('LEFT', row, 'LEFT', 14, 0)
        local title = makeLabel(row, 13, true, text)
        title:SetPoint('LEFT', dot, 'RIGHT', 10, 0)
        title:SetWidth(196)
        title:SetJustifyH('LEFT')
        title:SetText(titleText)
        local meta = makeLabel(row, 12, false, muted)
        meta:SetPoint('LEFT', title, 'RIGHT', 12, 0)
        meta:SetWidth(420)
        meta:SetJustifyH('LEFT')
        return row, meta
    end

    local gRow, gMeta = makeCompactRow(0, T('Групи та LFG'))
    local gGroupsBtn = makeButton(gRow, T('Групи >'), 90, 26, nil, function() openGroups('all') end)
    gGroupsBtn:SetPoint('RIGHT', gRow, 'RIGHT', -12, 0)
    local gLfgBtn = makeButton(gRow, T('LFG >'), 84, 26, nil, function() openGroups('lfg') end)
    gLfgBtn:SetPoint('RIGHT', gGroupsBtn, 'LEFT', -8, 0)
    ui.quietGroupsRow = gRow
    ui.quietGroupsMeta = gMeta

    local eRow, eMeta = makeCompactRow(-50, T('Найближчі івенти'))
    local eBtn = makeButton(eRow, T('Календар >'), 112, 26, nil, function() openEvents(nil) end)
    eBtn:SetPoint('RIGHT', eRow, 'RIGHT', -12, 0)
    ui.quietEventsRow = eRow
    ui.quietEventsMeta = eMeta

    local oRow, oMeta = makeCompactRow(-100, T('Замовлення майстерні'))
    local oBtn = makeButton(oRow, T('Майстерня >'), 112, 26, nil, openWorkshopOrders)
    oBtn:SetPoint('RIGHT', oRow, 'RIGHT', -12, 0)
    ui.quietOrdersRow = oRow
    ui.quietOrdersMeta = oMeta

    -- Left Top: Статики гільдії (y = -156, h = 186)
    local staticsCard = makePanel(container, 0, -156, COL_W, 186)
    makeCardHeader(staticsCard, T('Статики гільдії'), T('Статики >'), 116, function() openStatics(nil) end)
    staticsCard.rows = {}
    for i = 1, 3 do
        local row = makeRowButton(staticsCard, 8, -40 - (i - 1) * 46, COL_W - 16, 42)
        row.title = makeLabel(row, 12, true, text)
        row.title:SetPoint('TOPLEFT', row, 'TOPLEFT', 8, -4)
        row.title:SetWidth(COL_W - 130)
        row.title:SetJustifyH('LEFT')
        row.sub = makeLabel(row, 11, false, muted)
        row.sub:SetPoint('TOPLEFT', row, 'TOPLEFT', 8, -22)
        row.sub:SetWidth(COL_W - 130)
        row.sub:SetJustifyH('LEFT')
        row.count = makeLabel(row, 12, true, gold)
        row.count:SetPoint('TOPRIGHT', row, 'TOPRIGHT', -8, -4)
        row.count:SetJustifyH('RIGHT')
        row.badge = makeLabel(row, 11, false, muted)
        row.badge:SetPoint('TOPRIGHT', row, 'TOPRIGHT', -8, -22)
        row.badge:SetJustifyH('RIGHT')
        row:SetScript('OnClick', function(self) openStatics(self.staticId) end)
        staticsCard.rows[i] = row
    end
    staticsCard.empty = makeLabel(staticsCard, 12, false, muted)
    staticsCard.empty:SetPoint('TOPLEFT', staticsCard, 'TOPLEFT', 16, -54)
    staticsCard.empty:SetText(T('Статики ще не додані'))
    staticsCard.empty:Hide()
    ui.quietStaticsCard = staticsCard

    -- Left Bottom: Останні події ростера (y = -354, h = 198) — ONLY shown in quiet mode
    local histCard = makePanel(container, 0, -354, COL_W, 198)
    makeCardHeader(histCard, T('Останні події ростера'), T('Історія >'), 80, openRosterHistoryReadOnly)
    histCard.rows = {}
    for i = 1, 6 do
        local row = makeRowButton(histCard, 8, -38 - (i - 1) * 26, COL_W - 16, 24)
        row.dot = makeDot(row, 6, muted)
        row.dot:SetPoint('LEFT', row, 'LEFT', 8, 0)
        row.time = makeLabel(row, 10, false, muted)
        row.time:SetPoint('RIGHT', row, 'RIGHT', -8, 0)
        row.time:SetWidth(72)
        row.time:SetJustifyH('RIGHT')
        row.text = makeLabel(row, 11, false, text)
        row.text:SetPoint('LEFT', row, 'LEFT', 22, 0)
        row.text:SetWidth(COL_W - 16 - 22 - 86)
        row.text:SetJustifyH('LEFT')
        row:SetScript('OnClick', openRosterHistoryReadOnly)
        histCard.rows[i] = row
    end
    histCard.empty = makeLabel(histCard, 12, false, muted)
    histCard.empty:SetPoint('TOPLEFT', histCard, 'TOPLEFT', 16, -52)
    histCard.empty:SetText(T('Немає збережених подій ростера'))
    histCard.empty:Hide()
    ui.quietHistoryCard = histCard

    -- Right Full: Зараз онлайн у гільдії (y = -156, h = 396)
    local onlineCard = makePanel(container, RIGHT_X, -156, COL_W, 396)
    makeCardHeader(onlineCard, T('Зараз онлайн у гільдії'), T('Ростер >'), 76, openRosterList)
    onlineCard.statsLink = makeLinkButton(onlineCard, T('Статистика >'), 88, openRosterStats)
    onlineCard.statsLink:SetPoint('TOPRIGHT', onlineCard, 'TOPRIGHT', -92, -9)

    onlineCard.classChips = {}
    for i = 1, 9 do
        local col = (i - 1) % 3
        local rowIdx = math.floor((i - 1) / 3)
        local chip = CreateFrame('Frame', nil, onlineCard)
        chip:SetSize(134, 18)
        chip:SetPoint('TOPLEFT', onlineCard, 'TOPLEFT', 14 + col * 141, -38 - rowIdx * 20)
        chip.swatch = makeDot(chip, 7, gold)
        chip.swatch:SetPoint('LEFT', chip, 'LEFT', 0, 0)
        chip.label = makeLabel(chip, 11, false, muted)
        chip.label:SetPoint('LEFT', chip.swatch, 'RIGHT', 5, 0)
        chip.label:SetWidth(118)
        chip.label:SetJustifyH('LEFT')
        chip:Hide()
        onlineCard.classChips[i] = chip
    end
    makeDivider(onlineCard, -102, 12)

    onlineCard.rows = {}
    for i = 1, 8 do
        local row = makeRowButton(onlineCard, 8, -110 - (i - 1) * 34, COL_W - 16, 30)
        row.level = makeLabel(row, 11, false, muted)
        row.level:SetPoint('LEFT', row, 'LEFT', 8, 0)
        row.level:SetWidth(24)
        row.level:SetJustifyH('RIGHT')
        row.name = makeLabel(row, 12, false, text)
        row.name:SetPoint('LEFT', row, 'LEFT', 40, 0)
        row.name:SetWidth(180)
        row.name:SetJustifyH('LEFT')
        row.zone = makeLabel(row, 11, false, muted)
        row.zone:SetPoint('LEFT', row, 'LEFT', 226, 0)
        row.zone:SetPoint('RIGHT', row, 'RIGHT', -8, 0)
        row.zone:SetJustifyH('RIGHT')
        row:SetScript('OnClick', openRosterList)
        onlineCard.rows[i] = row
    end
    onlineCard.empty = makeLabel(onlineCard, 12, false, muted)
    onlineCard.empty:SetPoint('TOPLEFT', onlineCard, 'TOPLEFT', 16, -84)
    onlineCard.empty:SetText(T('Немає даних про онлайн-склад'))
    onlineCard.empty:Hide()
    ui.quietOnlineCard = onlineCard

    return container
end

local function createPage(parent)
    local page = CreateFrame('Frame', nil, parent)
    page:SetSize(PAGE_WIDTH, PAGE_HEIGHT)
    pageFrame = page

    local topBar = CreateFrame('Frame', nil, page)
    topBar:SetSize(480, 28)
    topBar:SetPoint('TOPRIGHT', page, 'TOPRIGHT', 0, 0)

    local createBtn = makeButton(topBar, T('+ Створити групу'), 146, 26, 'primary', function() openGroups('create') end)
    createBtn:SetPoint('RIGHT', topBar, 'RIGHT', 0, 0)
    local lfgBtn = makeButton(topBar, T('+ Запис в LFG'), 132, 26, nil, openLfgSignup)
    lfgBtn:SetPoint('RIGHT', createBtn, 'LEFT', -8, 0)

    if OldKraken.UIStyle and type(OldKraken.UIStyle.Chip) == 'function' then
        local onlineChip = OldKraken.UIStyle.Chip(topBar, '', {width = 148, height = 26, center = true, rounded = true})
        onlineChip:SetPoint('RIGHT', lfgBtn, 'LEFT', -8, 0)
        onlineChip:EnableMouse(false)
        onlineChip:SetText(string.format(T('Онлайн %d / %d'), 0, 0))
        ui.onlineChip = onlineChip
        ui.onlineText = onlineChip
    else
        local onlinePill = makePillBadge(topBar, 148, 26, 0.04, 0.075, 0.065, 0.92, 0.16, 0.38, 0.28, 0.72)
        onlinePill:SetPoint('RIGHT', lfgBtn, 'LEFT', -8, 0)
        local onlineDot = makeDot(onlinePill, 8, getColor('online'))
        onlineDot:SetPoint('LEFT', onlinePill, 'LEFT', 10, 0)
        local onlineText = makeLabel(onlinePill, 12, false, getColor('text'))
        onlineText:SetPoint('LEFT', onlineDot, 'RIGHT', 7, 0)
        onlineText:SetText(string.format(T('Онлайн: %d / %d'), 0, 0))
        ui.onlineText = onlineText
    end
    ui.createGroupButton = createBtn
    ui.lfgButton = lfgBtn
    ui.topBar = topBar

    ui.activeContainer = buildActiveView(page)
    ui.quietContainer = buildQuietView(page)

    page:SetScript('OnShow', function() Pulse:Refresh() end)
    Pulse:Refresh()
    return page
end

if not listenersRegistered and type(OldKraken.On) == 'function' then
    listenersRegistered = true
    for _, eventName in ipairs(REFRESH_EVENTS) do
        OldKraken:On(eventName, onDataEvent)
    end
    OldKraken:On('WORKSHOP_ITEM_DATA_CHANGED', onOrderItemDataEvent)
end

if OldKraken.UIHub and type(OldKraken.UIHub.RegisterPage) == 'function' then
    OldKraken.UIHub:RegisterPage('pulse', 'Огляд', '00', createPage)
end
