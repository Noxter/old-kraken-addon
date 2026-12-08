-- Guild Statics UIHub page: Browse (+ My Applications), Author/RL, Details/Apply, and Armory copy modal.
OldKraken = OldKraken or {}
local T = OldKraken.Translate or function(text) return text end
local UIStyle = OldKraken.UIStyle
local Statics = OldKraken.GuildStatics

if not Statics then return end

local MEDIA_PATH = 'Interface\\AddOns\\' .. (OldKraken.name or 'OldKraken') .. '\\Media\\'
local ONLINE_TEX = MEDIA_PATH .. 'StatusOnline.tga'
local OFFLINE_TEX = MEDIA_PATH .. 'StatusOffline.tga'

local STYLE_LABELS = { progress = 'Прогрес', casual = 'Казуал', hardcore = 'Хардкор' }
local ROLE_LABELS = { T = 'Танк', H = 'Хіл', D = 'ДД' }
local DAYS_ORDER = { 'Пн', 'Вт', 'Ср', 'Чт', 'Пт', 'Сб', 'Нд' }
local STATUS_LABELS = { pending = 'Очікує', accepted = 'Прийнято', rejected = 'Відхилено' }

local CONTENT_W = 884
local CARD_W = 428
local CARD_H = 216
local CARD_GAP = 14

local pageFrame, scrollChild, refreshUI
local currentView = 'browse' -- 'browse' | 'author' | 'details'
local selectedStaticId = nil
local pendingDeepLinkId = nil
local showMyApps = false
local filters = { openOnly = true, role = nil } -- role: nil | 'T' | 'H' | 'D'
local armoryDialog = nil
local cooldownTicker = nil

local function classHex(classFile)
    local c = type(RAID_CLASS_COLORS) == 'table' and classFile and RAID_CLASS_COLORS[classFile]
    if c then
        return string.format('ff%02x%02x%02x', math.floor((c.r or 1) * 255), math.floor((c.g or 1) * 255), math.floor((c.b or 1) * 255))
    end
    return 'fff3ebd3'
end

local function coloredName(name, classFile)
    return '|c' .. classHex(classFile) .. tostring(name or '') .. '|r'
end

local function makeLabel(parent, size, bold, color)
    local fs = parent:CreateFontString(nil, 'OVERLAY', 'GameFontHighlight')
    if UIStyle.Font then UIStyle.Font(fs, size or 13, bold) end
    if color then fs:SetTextColor(color[1], color[2], color[3], color[4] or 1) end
    return fs
end

local function makeButton(parent, variant, options)
    local btn = CreateFrame('Button', nil, parent, 'UIPanelButtonTemplate')
    if variant ~= false then
        UIStyle.Button(btn, variant, options)
    end
    return btn
end

local function stylePillButton(btn, active)
    local c = UIStyle.Colors
    if active then
        UIStyle.Button(btn, 'primary', { rounded = true })
    else
        UIStyle.Button(btn, nil, { rounded = true })
        if btn.SetBackdropColor then
            btn:SetBackdropColor(c.panel[1], c.panel[2], c.panel[3], 0.95)
        end
    end
end

local function showArmoryDialog(charName)
    local url = Statics:BuildArmoryUrl(charName)
    if url == '' then return end
    if not armoryDialog then
        armoryDialog = CreateFrame('Frame', 'OldKrakenStaticsArmoryFrame', UIParent, 'BasicFrameTemplateWithInset')
        armoryDialog:SetSize(520, 128)
        armoryDialog:SetPoint('CENTER')
        armoryDialog:EnableMouse(true)
        armoryDialog:SetMovable(true)
        armoryDialog:RegisterForDrag('LeftButton')
        armoryDialog:SetScript('OnDragStart', armoryDialog.StartMoving)
        armoryDialog:SetScript('OnDragStop', armoryDialog.StopMovingOrSizing)
        if type(UISpecialFrames) == 'table' then
            table.insert(UISpecialFrames, 'OldKrakenStaticsArmoryFrame')
        end
        UIStyle.Window(armoryDialog)
        armoryDialog:SetFrameStrata('DIALOG')
        armoryDialog.title = armoryDialog.TitleText or makeLabel(armoryDialog, 14, true, UIStyle.Colors.brandGold)
        armoryDialog.title:SetText(T('Armory (Ctrl+C для копіювання)'))

        local box = CreateFrame('EditBox', nil, armoryDialog, 'InputBoxTemplate')
        UIStyle.Input(box, { rounded = true })
        box:SetSize(480, 30)
        box:SetPoint('CENTER', armoryDialog, 'CENTER', 0, -6)
        box:SetAutoFocus(true)
        box:SetScript('OnEscapePressed', function() armoryDialog:Hide() end)
        box:SetScript('OnEnterPressed', function() armoryDialog:Hide() end)
        armoryDialog.box = box
    end
    armoryDialog.box:SetText(url)
    armoryDialog:Show()
    if armoryDialog.box.SetFocus then armoryDialog.box:SetFocus() end
    if armoryDialog.box.HighlightText then armoryDialog.box:HighlightText() end
end

local function makeArmoryButton(parent, charName)
    local btn = makeButton(parent, nil, { rounded = true })
    btn:SetSize(58, 20)
    btn:SetText('Armory')
    btn:SetScript('OnClick', function() showArmoryDialog(charName) end)
    return btn
end

StaticPopupDialogs.OLDKRAKEN_STATIC_DELETE = {
    text = T('Видалити статик «%s»? Усі дані та чергу заявок буде очищено.'),
    button1 = T('Видалити'),
    button2 = T('Назад'),
    timeout = 0,
    whileDead = true,
    hideOnEscape = true,
    preferredIndex = 3,
    OnAccept = function(_, callback)
        if type(callback) == 'function' then callback() end
    end,
}

local function stopCooldownTimer()
    if cooldownTicker and type(cooldownTicker.Cancel) == 'function' then
        cooldownTicker:Cancel()
    end
    cooldownTicker = nil
end

local function releasePool(pool)
    for i = #pool, 1, -1 do
        local f = pool[i]
        f:Hide()
        f:ClearAllPoints()
    end
end

local function createStaticCard(parent, s, x, y, onAction, previewMode)
    local c = UIStyle.Colors
    local card = CreateFrame('Frame', nil, parent)
    card:SetSize(CARD_W, CARD_H)
    card:SetPoint('TOPLEFT', parent, 'TOPLEFT', x, y)
    UIStyle.Panel(card, 0, 0, CARD_W, CARD_H)

    local title = makeLabel(card, 15, true, c.text)
    title:SetPoint('TOPLEFT', card, 'TOPLEFT', 12, -10)
    title:SetWidth(270)
    title:SetJustifyH('LEFT')
    title:SetText(s.name ~= '' and s.name or T('Назва статика'))

    local sizeBadge = makeLabel(card, 11, true, c.brandGold)
    sizeBadge:SetPoint('TOPRIGHT', card, 'TOPRIGHT', -12, -12)
    sizeBadge:SetText(string.format('%d ppl · %s', tonumber(s.size) or 20, T(STYLE_LABELS[s.style] or 'Прогрес')))

    local dot = card:CreateTexture(nil, 'ARTWORK')
    dot:SetSize(10, 10)
    dot:SetPoint('TOPLEFT', title, 'BOTTOMLEFT', 0, -5)
    local rlOnline = previewMode or Statics:IsPlayerOnline(s.rl)
    dot:SetTexture(rlOnline and ONLINE_TEX or OFFLINE_TEX)

    local rlText = makeLabel(card, 12, false, c.mutedText)
    rlText:SetPoint('LEFT', dot, 'RIGHT', 6, 0)
    rlText:SetText(T('РЛ: ') .. (s.rl or ''))

    local filled = #(s.roster or {})
    local size = tonumber(s.size) or 20
    local daysText = table.concat(s.days or {}, '/')
    local meta = makeLabel(card, 12, false, c.text)
    meta:SetPoint('TOPLEFT', dot, 'BOTTOMLEFT', 0, -8)
    meta:SetWidth(CARD_W - 24)
    meta:SetJustifyH('LEFT')
    meta:SetText(string.format('%s %s–%s · %s · %s %d/%d',
        daysText, s.timeStart or '20:00', s.timeEnd or '23:00', s.loot or 'MS > OS', T('Склад:'), filled, size))

    local needs = s.needs or { T = 0, H = 0, D = 0 }
    local rx = 12
    for _, roleKey in ipairs({ 'T', 'H', 'D' }) do
        local cnt = tonumber(needs[roleKey]) or 0
        local pill = UIStyle.PanelFrame(card, cnt > 0 and 'selEdge' or 'panelEdge')
        pill:SetSize(74, 22)
        pill:SetPoint('TOPLEFT', card, 'TOPLEFT', rx, -80)
        local pText = makeLabel(pill, 11, cnt > 0, cnt > 0 and c.text or c.mutedText)
        pText:SetPoint('CENTER')
        pText:SetText(T(ROLE_LABELS[roleKey]) .. ': ' .. cnt)
        rx = rx + 80
    end

    local desc = makeLabel(card, 12, false, c.mutedText)
    desc:SetPoint('TOPLEFT', card, 'TOPLEFT', 12, -110)
    desc:SetSize(CARD_W - 24, 54)
    desc:SetJustifyH('LEFT')
    desc:SetJustifyV('TOP')
    if desc.SetWordWrap then desc:SetWordWrap(true) end
    desc:SetText(s.desc or '')

    local totalNeed = (needs.T or 0) + (needs.H or 0) + (needs.D or 0)
    local statusText, statusColor
    if not s.open then
        statusText = T('Набір закрито')
        statusColor = c.mutedText
    elseif filled >= size or totalNeed == 0 then
        statusText = T('Набір у резерв')
        statusColor = c.brandGold
    else
        statusText = string.format(T('Місць: %d'), totalNeed)
        statusColor = { 0.41, 0.86, 0.55 }
    end

    local statusLbl = makeLabel(card, 12, true, statusColor)
    statusLbl:SetPoint('BOTTOMLEFT', card, 'BOTTOMLEFT', 12, 14)
    statusLbl:SetText(statusText)

    if not previewMode then
        local me = Statics:GetPlayerIdentity()
        local isOwner = (s.rl == me)
        local btn = makeButton(card, isOwner and 'primary' or nil, { rounded = true })
        btn:SetSize(136, 26)
        btn:SetPoint('BOTTOMRIGHT', card, 'BOTTOMRIGHT', -12, 10)
        if isOwner then
            local pendingCnt = Statics:GetPendingInboxCount(s.id)
            if pendingCnt > 0 then
                btn:SetText(string.format('%s |cffe0b052(%d)|r', T('Керувати'), pendingCnt))
            else
                btn:SetText(T('Керувати'))
            end
        elseif s.open then
            btn:SetText(T('Деталі / Заявка'))
        else
            btn:SetText(T('Склад'))
        end
        btn:SetScript('OnClick', function() onAction(s, isOwner) end)
    end

    return card
end

-- Screen state holders
local dynamicWidgets = {}
local function clearDynamic()
    stopCooldownTimer()
    for i = #dynamicWidgets, 1, -1 do
        local w = dynamicWidgets[i]
        w:Hide()
        w:SetParent(nil)
        dynamicWidgets[i] = nil
    end
end

local function track(w)
    dynamicWidgets[#dynamicWidgets + 1] = w
    return w
end

local function renderBrowse()
    local c = UIStyle.Colors

    -- Filter bar panel (framed like GuildRoster)
    local filterBar = track(CreateFrame('Frame', nil, scrollChild))
    filterBar:SetSize(CONTENT_W, 44)
    filterBar:SetPoint('TOPLEFT', scrollChild, 'TOPLEFT', 0, -2)
    UIStyle.Panel(filterBar, 0, 0, CONTENT_W, 44)

    local openBtn = makeButton(filterBar, false)
    openBtn:SetSize(126, 28)
    openBtn:SetPoint('LEFT', filterBar, 'LEFT', 10, 0)
    stylePillButton(openBtn, filters.openOnly)
    openBtn:SetText(T('Тільки відкриті'))
    openBtn:SetScript('OnClick', function()
        filters.openOnly = not filters.openOnly
        refreshUI()
    end)

    local rx = 144
    for _, rKey in ipairs({ 'T', 'H', 'D' }) do
        local rBtn = makeButton(filterBar, false)
        rBtn:SetSize(64, 28)
        rBtn:SetPoint('LEFT', filterBar, 'LEFT', rx, 0)
        stylePillButton(rBtn, filters.role == rKey)
        rBtn:SetText(T(ROLE_LABELS[rKey]))
        rBtn:SetScript('OnClick', function()
            filters.role = (filters.role == rKey) and nil or rKey
            refreshUI()
        end)
        rx = rx + 70
    end

    local newBtn = makeButton(filterBar, 'primary', { rounded = true })
    newBtn:SetSize(134, 28)
    newBtn:SetPoint('RIGHT', filterBar, 'RIGHT', -10, 0)
    newBtn:SetText(T('+ Новий статик'))
    newBtn:SetScript('OnClick', function()
        selectedStaticId = nil
        currentView = 'author'
        refreshUI()
    end)

    local myApps = Statics:GetMyApplications()
    local appsBtn = makeButton(filterBar, false)
    appsBtn:SetSize(148, 28)
    appsBtn:SetPoint('RIGHT', newBtn, 'LEFT', -8, 0)
    stylePillButton(appsBtn, showMyApps)
    appsBtn:SetText(string.format(T('Мої заявки (%d)'), #myApps))
    appsBtn:SetScript('OnClick', function()
        showMyApps = not showMyApps
        refreshUI()
    end)

    local cursorY = -56

    -- Expandable My Applications block
    if showMyApps then
        local panelH = math.max(54, 22 + #myApps * 28)
        local appsPanel = track(CreateFrame('Frame', nil, scrollChild))
        appsPanel:SetSize(CONTENT_W, panelH)
        appsPanel:SetPoint('TOPLEFT', scrollChild, 'TOPLEFT', 0, cursorY)
        UIStyle.Panel(appsPanel, 0, 0, CONTENT_W, panelH)

        if #myApps == 0 then
            local empty = makeLabel(appsPanel, 12, false, c.mutedText)
            empty:SetPoint('CENTER')
            empty:SetText(T('У вас поки немає надісланих заявок.'))
        else
            for idx, app in ipairs(myApps) do
                local rowY = -10 - (idx - 1) * 28
                local linkBtn = CreateFrame('Button', nil, appsPanel)
                linkBtn:SetSize(250, 22)
                linkBtn:SetPoint('TOPLEFT', appsPanel, 'TOPLEFT', 12, rowY)
                local linkLbl = makeLabel(linkBtn, 12, true, c.brandGold)
                linkLbl:SetPoint('LEFT')
                linkLbl:SetText(app.staticName or app.staticId)
                linkBtn:SetScript('OnClick', function()
                    if Statics:GetStatic(app.staticId) then
                        selectedStaticId = app.staticId
                        currentView = 'details'
                        refreshUI()
                    end
                end)

                local charLbl = makeLabel(appsPanel, 12, false, c.text)
                charLbl:SetPoint('LEFT', linkBtn, 'RIGHT', 10, 0)
                charLbl:SetText(string.format('%s (%s)', coloredName(app.applicant, app.classFile), T(ROLE_LABELS[app.role] or 'ДД')))

                local stColor = app.status == 'accepted' and { 0.41, 0.86, 0.55 }
                    or (app.status == 'rejected' and { 1, 0.48, 0.43 } or c.brandGold)
                local stLbl = makeLabel(appsPanel, 12, true, stColor)
                stLbl:SetPoint('RIGHT', appsPanel, 'RIGHT', app.status == 'pending' and -110 or -12, rowY - 11 + panelH / 2)
                stLbl:ClearAllPoints()
                stLbl:SetPoint('TOPRIGHT', appsPanel, 'TOPRIGHT', app.status == 'pending' and -114 or -14, rowY - 4)
                stLbl:SetText(T(STATUS_LABELS[app.status] or 'Очікує'))

                if app.status == 'pending' then
                    local wBtn = makeButton(appsPanel, nil, { rounded = true })
                    wBtn:SetSize(92, 22)
                    wBtn:SetPoint('TOPRIGHT', appsPanel, 'TOPRIGHT', -12, rowY)
                    wBtn:SetText(T('Відкликати'))
                    wBtn:SetScript('OnClick', function()
                        Statics:WithdrawMyApplication(app.staticId, app.applicant)
                        refreshUI()
                    end)
                end
            end
        end
        cursorY = cursorY - panelH - 12
    end

    -- Filter statics list
    local list = {}
    for _, s in ipairs(Statics:ListStatics()) do
        local okOpen = (not filters.openOnly) or s.open
        local okRole = (not filters.role) or ((s.needs and s.needs[filters.role] or 0) > 0)
        if okOpen and okRole then
            list[#list + 1] = s
        end
    end

    if #list == 0 then
        local emptyPanel = track(CreateFrame('Frame', nil, scrollChild))
        emptyPanel:SetSize(CONTENT_W, 88)
        emptyPanel:SetPoint('TOPLEFT', scrollChild, 'TOPLEFT', 0, cursorY)
        UIStyle.Panel(emptyPanel, 0, 0, CONTENT_W, 88)

        local empty = makeLabel(emptyPanel, 13, false, c.mutedText)
        empty:SetPoint('CENTER', emptyPanel, 'CENTER', 0, 0)
        empty:SetWidth(CONTENT_W - 40)
        empty:SetJustifyH('CENTER')
        empty:SetText(T('Немає статиків за обраними фільтрами. Створіть перший або змініть фільтри.'))
        scrollChild:SetHeight(math.abs(cursorY) + 120)
        return
    end

    for i, s in ipairs(list) do
        local col = (i - 1) % 2
        local row = math.floor((i - 1) / 2)
        local cx = col * (CARD_W + CARD_GAP)
        local cy = cursorY - row * (CARD_H + CARD_GAP)
        track(createStaticCard(scrollChild, s, cx, cy, function(item, isOwner)
            selectedStaticId = item.id
            currentView = isOwner and 'author' or 'details'
            refreshUI()
        end, false))
    end

    local totalRows = math.ceil(#list / 2)
    scrollChild:SetHeight(math.abs(cursorY) + totalRows * (CARD_H + CARD_GAP) + 20)
end

local function renderAuthor()
    local c = UIStyle.Colors
    local editing = selectedStaticId and Statics:GetStatic(selectedStaticId) or nil
    local me = Statics:GetPlayerIdentity() or ''

    local draft = editing and {
        id = editing.id,
        name = editing.name,
        rl = editing.rl,
        size = editing.size,
        style = editing.style,
        loot = editing.loot,
        days = {},
        timeStart = editing.timeStart,
        timeEnd = editing.timeEnd,
        open = editing.open,
        needs = { T = editing.needs.T or 0, H = editing.needs.H or 0, D = editing.needs.D or 0 },
        desc = editing.desc or '',
        roster = editing.roster or {},
    } or {
        id = nil,
        name = '',
        rl = me,
        size = 20,
        style = 'progress',
        loot = 'MS > OS',
        days = { 'Ср', 'Нд' },
        timeStart = '20:00',
        timeEnd = '23:00',
        open = true,
        needs = { T = 1, H = 2, D = 5 },
        desc = '',
        roster = {},
    }
    if editing then
        for _, d in ipairs(editing.days or {}) do draft.days[#draft.days + 1] = d end
    end

    local dirty = not editing

    -- Header
    local hdr = track(makeLabel(scrollChild, 16, true, c.brandGold))
    hdr:SetPoint('TOPLEFT', scrollChild, 'TOPLEFT', 0, -6)
    hdr:SetText(editing and (T('Редагування: ') .. editing.name) or T('Новий статик'))

    local backBtn = track(makeButton(scrollChild, nil, { rounded = true }))
    backBtn:SetSize(130, 26)
    backBtn:SetPoint('TOPRIGHT', scrollChild, 'TOPRIGHT', 0, -4)
    backBtn:SetText(T('← До вітрини'))
    backBtn:SetScript('OnClick', function()
        currentView = 'browse'
        refreshUI()
    end)

    -- Left column (form + roster)
    local leftW = 436
    local formPanel = track(CreateFrame('Frame', nil, scrollChild))
    formPanel:SetSize(leftW, 438)
    formPanel:SetPoint('TOPLEFT', scrollChild, 'TOPLEFT', 0, -38)
    UIStyle.Panel(formPanel, 0, 0, leftW, 438)

    local saveBtn, announceBtn, previewCardHolder

    local function updateSaveState()
        if saveBtn then
            if editing then
                saveBtn:SetEnabled(dirty)
            else
                saveBtn:SetEnabled(true)
            end
        end
    end

    local function refreshPreview()
        if not previewCardHolder then return end
        for _, ch in ipairs({ previewCardHolder:GetChildren() }) do
            ch:Hide()
            ch:SetParent(nil)
        end
        createStaticCard(previewCardHolder, draft, 0, 0, function() end, true)
    end

    local function markDirty()
        dirty = true
        updateSaveState()
        refreshPreview()
    end

    -- Name
    local nameLbl = makeLabel(formPanel, 12, false, c.mutedText)
    nameLbl:SetPoint('TOPLEFT', formPanel, 'TOPLEFT', 12, -12)
    nameLbl:SetText(T('Назва'))
    local nameBox = CreateFrame('EditBox', nil, formPanel, 'InputBoxTemplate')
    UIStyle.Input(nameBox, { rounded = true })
    nameBox:SetSize(240, 26)
    nameBox:SetPoint('TOPLEFT', formPanel, 'TOPLEFT', 12, -30)
    nameBox:SetMaxBytes(60)
    nameBox:SetText(draft.name)
    nameBox:SetScript('OnTextChanged', function(self)
        draft.name = self:GetText()
        markDirty()
    end)

    -- Loot
    local lootLbl = makeLabel(formPanel, 12, false, c.mutedText)
    lootLbl:SetPoint('TOPLEFT', formPanel, 'TOPLEFT', 264, -12)
    lootLbl:SetText(T('Лут'))
    local lootBox = CreateFrame('EditBox', nil, formPanel, 'InputBoxTemplate')
    UIStyle.Input(lootBox, { rounded = true })
    lootBox:SetSize(160, 26)
    lootBox:SetPoint('TOPLEFT', formPanel, 'TOPLEFT', 264, -30)
    lootBox:SetMaxBytes(32)
    lootBox:SetText(draft.loot)
    lootBox:SetScript('OnTextChanged', function(self)
        draft.loot = self:GetText()
        markDirty()
    end)

    -- Size buttons
    local sizeLbl = makeLabel(formPanel, 12, false, c.mutedText)
    sizeLbl:SetPoint('TOPLEFT', formPanel, 'TOPLEFT', 12, -64)
    sizeLbl:SetText(T('Формат'))
    local sizeBtns = {}
    for idx, sz in ipairs({ 10, 20, 40 }) do
        local b = makeButton(formPanel, false)
        b:SetSize(48, 24)
        b:SetPoint('TOPLEFT', formPanel, 'TOPLEFT', 12 + (idx - 1) * 52, -82)
        stylePillButton(b, draft.size == sz)
        b:SetText(tostring(sz))
        sizeBtns[sz] = b
        b:SetScript('OnClick', function()
            draft.size = sz
            for k, sb in pairs(sizeBtns) do stylePillButton(sb, k == sz) end
            markDirty()
        end)
    end

    -- Style buttons
    local styleLbl = makeLabel(formPanel, 12, false, c.mutedText)
    styleLbl:SetPoint('TOPLEFT', formPanel, 'TOPLEFT', 180, -64)
    styleLbl:SetText(T('Стиль'))
    local styleBtns = {}
    for idx, st in ipairs({ 'progress', 'casual', 'hardcore' }) do
        local b = makeButton(formPanel, false)
        b:SetSize(78, 24)
        b:SetPoint('TOPLEFT', formPanel, 'TOPLEFT', 180 + (idx - 1) * 82, -82)
        stylePillButton(b, draft.style == st)
        b:SetText(T(STYLE_LABELS[st]))
        styleBtns[st] = b
        b:SetScript('OnClick', function()
            draft.style = st
            for k, sb in pairs(styleBtns) do stylePillButton(sb, k == st) end
            markDirty()
        end)
    end

    -- Days
    local daysLbl = makeLabel(formPanel, 12, false, c.mutedText)
    daysLbl:SetPoint('TOPLEFT', formPanel, 'TOPLEFT', 12, -114)
    daysLbl:SetText(T('Дні рейдів'))
    local daySet = {}
    for _, d in ipairs(draft.days) do daySet[d] = true end
    for idx, d in ipairs(DAYS_ORDER) do
        local b = makeButton(formPanel, false)
        b:SetSize(36, 24)
        b:SetPoint('TOPLEFT', formPanel, 'TOPLEFT', 12 + (idx - 1) * 40, -132)
        stylePillButton(b, daySet[d] == true)
        b:SetText(d)
        b:SetScript('OnClick', function()
            daySet[d] = not daySet[d]
            draft.days = {}
            for _, dk in ipairs(DAYS_ORDER) do
                if daySet[dk] then draft.days[#draft.days + 1] = dk end
            end
            stylePillButton(b, daySet[d] == true)
            markDirty()
        end)
    end

    -- Time
    local timeLbl = makeLabel(formPanel, 12, false, c.mutedText)
    timeLbl:SetPoint('TOPLEFT', formPanel, 'TOPLEFT', 300, -114)
    timeLbl:SetText(T('Час (від–до)'))
    local tStartBox = CreateFrame('EditBox', nil, formPanel, 'InputBoxTemplate')
    UIStyle.Input(tStartBox, { rounded = true })
    tStartBox:SetSize(56, 24)
    tStartBox:SetPoint('TOPLEFT', formPanel, 'TOPLEFT', 300, -132)
        tStartBox:SetMaxLetters(5)
    tStartBox:SetText(draft.timeStart)
    tStartBox:SetScript('OnTextChanged', function(self)
        draft.timeStart = self:GetText()
        markDirty()
    end)

    local tEndBox = CreateFrame('EditBox', nil, formPanel, 'InputBoxTemplate')
    UIStyle.Input(tEndBox, { rounded = true })
    tEndBox:SetSize(56, 24)
    tEndBox:SetPoint('TOPLEFT', formPanel, 'TOPLEFT', 364, -132)
    tEndBox:SetMaxLetters(5)
    tEndBox:SetText(draft.timeEnd)
    tEndBox:SetScript('OnTextChanged', function(self)
        draft.timeEnd = self:GetText()
        markDirty()
    end)

    -- Needs
    local needsLbl = makeLabel(formPanel, 12, false, c.mutedText)
    needsLbl:SetPoint('TOPLEFT', formPanel, 'TOPLEFT', 12, -166)
    needsLbl:SetText(T('Потреба в ролях (Т / Х / Д)'))
    local nx = 12
    for _, rKey in ipairs({ 'T', 'H', 'D' }) do
        local rl = makeLabel(formPanel, 12, false, c.text)
        rl:SetPoint('TOPLEFT', formPanel, 'TOPLEFT', nx, -188)
        rl:SetText(T(ROLE_LABELS[rKey]) .. ':')
        local nb = CreateFrame('EditBox', nil, formPanel, 'InputBoxTemplate')
        UIStyle.Input(nb, { rounded = true })
        nb:SetSize(42, 24)
        nb:SetPoint('TOPLEFT', formPanel, 'TOPLEFT', nx + 48, -184)
        nb:SetNumeric(true)
        nb:SetMaxLetters(2)
        nb:SetText(tostring(draft.needs[rKey] or 0))
        nb:SetScript('OnTextChanged', function(self)
            draft.needs[rKey] = tonumber(self:GetText()) or 0
            markDirty()
        end)
        nx = nx + 110
    end

    -- Description (180 B, multiline, Enter clears focus, \n stripped)
    local descLbl = makeLabel(formPanel, 12, false, c.mutedText)
    descLbl:SetPoint('TOPLEFT', formPanel, 'TOPLEFT', 12, -218)
    descLbl:SetText(T('Опис (до 180 B)'))
    local descCounter = makeLabel(formPanel, 11, false, c.mutedText)
    descCounter:SetPoint('TOPRIGHT', formPanel, 'TOPRIGHT', -12, -218)

    local descPanel = CreateFrame('Frame', nil, formPanel)
    descPanel:SetSize(leftW - 24, 74)
    descPanel:SetPoint('TOPLEFT', formPanel, 'TOPLEFT', 12, -236)
    UIStyle.Panel(descPanel, 0, 0, leftW - 24, 74)

    local descBox = CreateFrame('EditBox', nil, descPanel)
    descBox:SetPoint('TOPLEFT', descPanel, 'TOPLEFT', 8, -6)
    descBox:SetPoint('BOTTOMRIGHT', descPanel, 'BOTTOMRIGHT', -8, 6)
    descBox:SetMultiLine(true)
    descBox:SetAutoFocus(false)
    if UIStyle.Font then UIStyle.Font(descBox, 12) end
    descBox:SetTextColor(c.text[1], c.text[2], c.text[3])
    descBox:SetText(draft.desc)
    descCounter:SetText(string.format('%d / 180 B', #draft.desc))
    descBox:SetScript('OnEnterPressed', function(self) self:ClearFocus() end)
    descBox:SetScript('OnEscapePressed', function(self) self:ClearFocus() end)
    descBox:SetScript('OnTextChanged', function(self)
        local raw = self:GetText() or ''
        local clean = Statics:TrimUtf8(raw, 180)
        if clean ~= raw and raw:find('[\r\n]') or #raw > 180 then
            self:SetText(clean)
        end
        draft.desc = clean
        descCounter:SetText(string.format('%d / 180 B', #clean))
        markDirty()
    end)

    -- Open toggle
    local openBtn = makeButton(formPanel, false)
    openBtn:SetSize(134, 26)
    openBtn:SetPoint('TOPLEFT', formPanel, 'TOPLEFT', 12, -322)
    stylePillButton(openBtn, draft.open)
    openBtn:SetText(draft.open and T('Набір відкрито') or T('Набір закрито'))
    openBtn:SetScript('OnClick', function()
        draft.open = not draft.open
        stylePillButton(openBtn, draft.open)
        openBtn:SetText(draft.open and T('Набір відкрито') or T('Набір закрито'))
        markDirty()
    end)

    -- Announce / Delete / Save buttons
    if editing then
        announceBtn = makeButton(formPanel, nil, { rounded = true })
        announceBtn:SetSize(156, 26)
        announceBtn:SetPoint('TOPLEFT', formPanel, 'TOPLEFT', 154, -322)

        local function updateAnnounceBtn()
            local rem = Statics:GetAnnounceCooldownRemaining(editing.id)
            if not editing.open then
                announceBtn:SetText(T('Анонсувати в /g'))
                announceBtn:SetEnabled(false)
            elseif rem > 0 then
                local mm = math.floor(rem / 60)
                local ss = rem % 60
                announceBtn:SetText(string.format(T('Анонс (%d:%02d)'), mm, ss))
                announceBtn:SetEnabled(false)
            else
                announceBtn:SetText(T('Анонсувати в /g'))
                announceBtn:SetEnabled(true)
            end
        end
        updateAnnounceBtn()
        announceBtn:SetScript('OnClick', function()
            if Statics:AnnounceStatic(editing.id) then
                updateAnnounceBtn()
            end
        end)
        if Statics:GetAnnounceCooldownRemaining(editing.id) > 0 and C_Timer and type(C_Timer.NewTicker) == 'function' then
            cooldownTicker = C_Timer.NewTicker(1, function()
                if not pageFrame or not pageFrame:IsShown() or currentView ~= 'author' then
                    stopCooldownTimer()
                    return
                end
                updateAnnounceBtn()
                if Statics:GetAnnounceCooldownRemaining(editing.id) <= 0 then
                    stopCooldownTimer()
                end
            end)
        end

        local delBtn = makeButton(formPanel, 'danger', { rounded = true })
        delBtn:SetSize(100, 28)
        delBtn:SetPoint('BOTTOMLEFT', formPanel, 'BOTTOMLEFT', 12, 12)
        delBtn:SetText(T('Видалити'))
        delBtn:SetScript('OnClick', function()
            if StaticPopup_Show then
                local dlg = StaticPopup_Show('OLDKRAKEN_STATIC_DELETE', editing.name)
                if dlg then
                    dlg.data = function()
                        Statics:DeleteStatic(editing.id)
                        selectedStaticId = nil
                        currentView = 'browse'
                        refreshUI()
                    end
                end
            else
                Statics:DeleteStatic(editing.id)
                selectedStaticId = nil
                currentView = 'browse'
                refreshUI()
            end
        end)
    end

    saveBtn = makeButton(formPanel, 'primary', { rounded = true })
    saveBtn:SetSize(196, 28)
    saveBtn:SetPoint('BOTTOMRIGHT', formPanel, 'BOTTOMRIGHT', -12, 12)
    saveBtn:SetText(editing and T('Зберегти зміни') or T('Створити й опублікувати'))
    saveBtn:SetScript('OnClick', function()
        local saved, err = Statics:SaveStatic(draft)
        if saved then
            selectedStaticId = saved.id
            refreshUI()
        elseif OldKraken.PrintError then
            OldKraken:PrintError(T('Перевірте поля статика: ') .. tostring(err))
        end
    end)
    updateSaveState()

    -- Right column: Live Preview + Inbox
    previewCardHolder = track(CreateFrame('Frame', nil, scrollChild))
    previewCardHolder:SetSize(CARD_W, CARD_H)
    previewCardHolder:SetPoint('TOPRIGHT', scrollChild, 'TOPRIGHT', 0, -38)
    refreshPreview()

    local rightY = -38 - CARD_H - 14
    local leftY = -490
    local rosterRows = 0

    if editing then
        local inbox = Statics:GetInboxForStatic(editing.id) or {}
        local inboxHdr = track(makeLabel(scrollChild, 14, true, c.brandGold))
        inboxHdr:SetPoint('TOPLEFT', scrollChild, 'TOPLEFT', CONTENT_W - CARD_W, rightY)
        inboxHdr:SetText(string.format(T('Черга заявок (%d)'), #inbox))
        rightY = rightY - 24

        if #inbox == 0 then
            local noApps = track(makeLabel(scrollChild, 12, false, c.mutedText))
            noApps:SetPoint('TOPLEFT', scrollChild, 'TOPLEFT', CONTENT_W - CARD_W, rightY)
            noApps:SetText(T('Поки немає вхідних заявок.'))
            rightY = rightY - 28
        else
            for _, app in ipairs(inbox) do
                local aCard = track(CreateFrame('Frame', nil, scrollChild))
                aCard:SetSize(CARD_W, 96)
                aCard:SetPoint('TOPLEFT', scrollChild, 'TOPLEFT', CONTENT_W - CARD_W, rightY)
                UIStyle.Panel(aCard, 0, 0, CARD_W, 96)

                local aName = makeLabel(aCard, 13, true, c.text)
                aName:SetPoint('TOPLEFT', aCard, 'TOPLEFT', 10, -8)
                aName:SetText(coloredName(app.applicant, app.classFile))

                local stLbl = makeLabel(aCard, 11, true, app.status == 'accepted' and { 0.41, 0.86, 0.55 }
                    or (app.status == 'rejected' and { 1, 0.48, 0.43 } or c.brandGold))
                stLbl:SetPoint('TOPRIGHT', aCard, 'TOPRIGHT', -76, -10)
                stLbl:SetText(T(STATUS_LABELS[app.status] or 'Очікує'))

                local armBtn = makeArmoryButton(aCard, app.applicant)
                armBtn:SetPoint('TOPRIGHT', aCard, 'TOPRIGHT', -10, -6)

                local info = makeLabel(aCard, 11, false, c.mutedText)
                info:SetPoint('TOPLEFT', aCard, 'TOPLEFT', 10, -28)
                info:SetText(string.format('%s · %s', T(ROLE_LABELS[app.role] or 'ДД'), T(app.attendance or 'full')))

                local note = makeLabel(aCard, 11, false, c.text)
                note:SetPoint('TOPLEFT', aCard, 'TOPLEFT', 10, -44)
                note:SetWidth(CARD_W - 20)
                note:SetJustifyH('LEFT')
                note:SetText(app.note or '')

                if app.status == 'pending' then
                    local accBtn = makeButton(aCard, 'primary', { rounded = true })
                    accBtn:SetSize(92, 22)
                    accBtn:SetPoint('BOTTOMRIGHT', aCard, 'BOTTOMRIGHT', -106, 8)
                    accBtn:SetText(T('Прийняти'))
                    accBtn:SetScript('OnClick', function()
                        Statics:DecideApplication(app.id, 'accepted')
                        refreshUI()
                    end)

                    local rejBtn = makeButton(aCard, 'danger', { rounded = true })
                    rejBtn:SetSize(90, 22)
                    rejBtn:SetPoint('BOTTOMRIGHT', aCard, 'BOTTOMRIGHT', -10, 8)
                    rejBtn:SetText(T('Відхилити'))
                    rejBtn:SetScript('OnClick', function()
                        Statics:DecideApplication(app.id, 'rejected')
                        refreshUI()
                    end)
                end
                rightY = rightY - 104
            end
        end

        -- Roster section below form (left column, 2-column member cards)
        local rosterHdr = track(makeLabel(scrollChild, 14, true, c.brandGold))
        rosterHdr:SetPoint('TOPLEFT', scrollChild, 'TOPLEFT', 0, leftY)
        rosterHdr:SetText(string.format(T('Склад статика (%d/%d)'), #draft.roster, draft.size))
        leftY = leftY - 24

        for idx, m in ipairs(draft.roster) do
            local col = (idx - 1) % 2
            local row = math.floor((idx - 1) / 2)
            local mCard = track(CreateFrame('Frame', nil, scrollChild))
            mCard:SetSize(214, 34)
            mCard:SetPoint('TOPLEFT', scrollChild, 'TOPLEFT', col * 222, leftY - row * 40)
            UIStyle.Panel(mCard, 0, 0, 214, 34)

            local mName = makeLabel(mCard, 12, true, c.text)
            mName:SetPoint('LEFT', mCard, 'LEFT', 8, 0)
            mName:SetText(string.format('%s (%s)', coloredName(m.name, m.classFile), T(ROLE_LABELS[m.role] or 'ДД')))

            local xBtn = makeButton(mCard, 'danger', { rounded = true })
            xBtn:SetSize(20, 20)
            xBtn:SetPoint('RIGHT', mCard, 'RIGHT', -6, 0)
            xBtn:SetText('×')
            xBtn:SetScript('OnClick', function()
                Statics:RemoveRosterMember(editing.id, m.name)
                refreshUI()
            end)

            local armBtn = makeArmoryButton(mCard, m.name)
            armBtn:SetPoint('RIGHT', xBtn, 'LEFT', -4, 0)
        end

        rosterRows = math.ceil(#draft.roster / 2)
    else
        local hintPanel = track(CreateFrame('Frame', nil, scrollChild))
        hintPanel:SetSize(CARD_W, 56)
        hintPanel:SetPoint('TOPLEFT', scrollChild, 'TOPLEFT', CONTENT_W - CARD_W, rightY)
        UIStyle.Panel(hintPanel, 0, 0, CARD_W, 56)

        local createHint = makeLabel(hintPanel, 12, false, c.mutedText)
        createHint:SetPoint('LEFT', hintPanel, 'LEFT', 12, 0)
        createHint:SetWidth(CARD_W - 24)
        createHint:SetJustifyH('LEFT')
        createHint:SetText(T('Склад статика, черга заявок і кнопка /g-анонсу з\'являться після публікації.'))
        rightY = rightY - 68
    end

    local leftEnd = math.abs(leftY) + rosterRows * 40 + 20
    local rightEnd = math.abs(rightY) + 20
    scrollChild:SetHeight(math.max(leftEnd, rightEnd, 510))
end

local function renderDetails()
    local c = UIStyle.Colors
    local s = selectedStaticId and Statics:GetStatic(selectedStaticId) or nil
    if not s then
        currentView = 'browse'
        renderBrowse()
        return
    end

    local hdr = track(makeLabel(scrollChild, 16, true, c.brandGold))
    hdr:SetPoint('TOPLEFT', scrollChild, 'TOPLEFT', 0, -6)
    hdr:SetText(T('Деталі статика'))

    local backBtn = track(makeButton(scrollChild, nil, { rounded = true }))
    backBtn:SetSize(130, 26)
    backBtn:SetPoint('TOPRIGHT', scrollChild, 'TOPRIGHT', 0, -4)
    backBtn:SetText(T('← До вітрини'))
    backBtn:SetScript('OnClick', function()
        currentView = 'browse'
        refreshUI()
    end)

    -- Left column: Info + Roster
    local leftCard = track(createStaticCard(scrollChild, s, 0, -38, function() end, true))
    local leftY = -38 - CARD_H - 14
    local filled = #(s.roster or {})
    local rosterHdr = track(makeLabel(scrollChild, 14, true, c.brandGold))
    rosterHdr:SetPoint('TOPLEFT', scrollChild, 'TOPLEFT', 0, leftY)
    rosterHdr:SetText(string.format(T('Склад (%d/%d)'), filled, s.size))
    leftY = leftY - 24

    for _, m in ipairs(s.roster or {}) do
        local row = track(CreateFrame('Frame', nil, scrollChild))
        row:SetSize(CARD_W, 32)
        row:SetPoint('TOPLEFT', scrollChild, 'TOPLEFT', 0, leftY)
        UIStyle.Panel(row, 0, 0, CARD_W, 32)

        local lbl = makeLabel(row, 12, true, c.text)
        lbl:SetPoint('LEFT', row, 'LEFT', 10, 0)
        lbl:SetText(string.format('%s · %s', coloredName(m.name, m.classFile), T(ROLE_LABELS[m.role] or 'ДД')))

        local armBtn = makeArmoryButton(row, m.name)
        armBtn:SetPoint('RIGHT', row, 'RIGHT', -8, 0)
        leftY = leftY - 38
    end

    -- Right column: Application Form
    local formPanel = track(CreateFrame('Frame', nil, scrollChild))
    formPanel:SetSize(CARD_W, 420)
    formPanel:SetPoint('TOPRIGHT', scrollChild, 'TOPRIGHT', 0, -38)
    UIStyle.Panel(formPanel, 0, 0, CARD_W, 420)

    local fHdr = makeLabel(formPanel, 14, true, c.brandGold)
    fHdr:SetPoint('TOPLEFT', formPanel, 'TOPLEFT', 12, -12)
    fHdr:SetText(T('Подача заявки'))

    -- Own characters from GuildRosterAlts
    local chars = OldKraken.GuildRosterAlts and OldKraken.GuildRosterAlts.GetOwnCharacters
        and OldKraken.GuildRosterAlts:GetOwnCharacters() or {}
    if #chars == 0 then
        local me = Statics:GetPlayerIdentity() or 'Player'
        local _, classFile = UnitClass and UnitClass('player')
        local lvl = UnitLevel and UnitLevel('player') or 60
        chars = { { name = me, level = lvl, classFile = classFile or 'WARRIOR', isMain = true } }
    end
    local selectedChar = chars[1]
    local selectedRole = 'D'
    local selectedAtt = 'full'
    local noteText = ''

    local charLbl = makeLabel(formPanel, 12, false, c.mutedText)
    charLbl:SetPoint('TOPLEFT', formPanel, 'TOPLEFT', 12, -38)
    charLbl:SetText(T('Персонаж (Мейн / Твінк)'))

    local submitBtn
    local function updateSubmitState()
        if not submitBtn then return end
        local me = Statics:GetPlayerIdentity()
        local isSelf = (s.rl == me)
        local rlOnline = isSelf or Statics:IsPlayerOnline(s.rl)
        local inRoster = Statics:IsInRoster(s.id, selectedChar.name)
        local existingApp = Statics:GetMyAppFor(s.id, selectedChar.name)

        if not s.open then
            submitBtn:SetText(T('Набір закрито'))
            submitBtn:SetEnabled(false)
        elseif inRoster then
            submitBtn:SetText(T('Ви вже в складі'))
            submitBtn:SetEnabled(false)
        elseif existingApp and existingApp.status == 'pending' then
            submitBtn:SetText(T('Заявку вже надіслано'))
            submitBtn:SetEnabled(false)
        elseif not rlOnline then
            submitBtn:SetText(T('РЛ офлайн — спробуйте пізніше'))
            submitBtn:SetEnabled(false)
        elseif filled >= s.size then
            submitBtn:SetText(T('Подати заявку в резерв'))
            submitBtn:SetEnabled(true)
        else
            submitBtn:SetText(T('Подати заявку'))
            submitBtn:SetEnabled(true)
        end
    end

    local charDropdown = CreateFrame('Frame', 'OldKrakenStaticsCharDropdown', formPanel, 'UIDropDownMenuTemplate')
    UIStyle.Dropdown(charDropdown, { width = CARD_W - 24 })
    charDropdown:SetPoint('TOPLEFT', formPanel, 'TOPLEFT', 0, -56)
    local function charDisplay(ch)
        return string.format('%s (%d %s · %s)', ch.name, tonumber(ch.level) or 60, ch.classFile or '', ch.isMain and T('Мейн') or T('Альт'))
    end
    if UIDropDownMenu_Initialize then
        UIDropDownMenu_Initialize(charDropdown, function()
            for _, ch in ipairs(chars) do
                local info = UIDropDownMenu_CreateInfo()
                info.text = charDisplay(ch)
                info.checked = (selectedChar.name == ch.name)
                info.func = function()
                    selectedChar = ch
                    UIDropDownMenu_SetText(charDropdown, charDisplay(ch))
                    updateSubmitState()
                end
                UIDropDownMenu_AddButton(info)
            end
        end)
        UIDropDownMenu_SetText(charDropdown, charDisplay(selectedChar))
    end

    -- Role selection
    local roleLbl = makeLabel(formPanel, 12, false, c.mutedText)
    roleLbl:SetPoint('TOPLEFT', formPanel, 'TOPLEFT', 12, -96)
    roleLbl:SetText(T('Роль'))
    local roleBtns = {}
    for idx, rKey in ipairs({ 'T', 'H', 'D' }) do
        local b = makeButton(formPanel, false)
        b:SetSize(84, 24)
        b:SetPoint('TOPLEFT', formPanel, 'TOPLEFT', 12 + (idx - 1) * 90, -114)
        stylePillButton(b, selectedRole == rKey)
        b:SetText(T(ROLE_LABELS[rKey]))
        roleBtns[rKey] = b
        b:SetScript('OnClick', function()
            selectedRole = rKey
            for k, rb in pairs(roleBtns) do stylePillButton(rb, k == rKey) end
        end)
    end

    -- Attendance dynamic options
    local attLbl = makeLabel(formPanel, 12, false, c.mutedText)
    attLbl:SetPoint('TOPLEFT', formPanel, 'TOPLEFT', 12, -148)
    attLbl:SetText(T('Відвідуваність'))
    local dayCount = #(s.days or {})
    local attOpts = { { key = 'full', label = T('Стабільно всі дні') } }
    if dayCount == 2 then
        attOpts[#attOpts + 1] = { key = 'partial', label = T('Частково (1 з 2 днів)') }
    elseif dayCount >= 3 then
        attOpts[#attOpts + 1] = { key = 'partial', label = string.format(T('Частково (не всі з %d днів)'), dayCount) }
    end
    attOpts[#attOpts + 1] = { key = 'reserve', label = T('Резерв / заміна') }

    local attBtns = {}
    for idx, opt in ipairs(attOpts) do
        local b = makeButton(formPanel, false)
        b:SetSize(CARD_W - 24, 24)
        b:SetPoint('TOPLEFT', formPanel, 'TOPLEFT', 12, -166 - (idx - 1) * 28)
        stylePillButton(b, selectedAtt == opt.key)
        b:SetText(opt.label)
        attBtns[opt.key] = b
        b:SetScript('OnClick', function()
            selectedAtt = opt.key
            for k, ab in pairs(attBtns) do stylePillButton(ab, k == opt.key) end
        end)
    end

    -- Note (150 B)
    local noteY = -166 - #attOpts * 28 - 8
    local noteLbl = makeLabel(formPanel, 12, false, c.mutedText)
    noteLbl:SetPoint('TOPLEFT', formPanel, 'TOPLEFT', 12, noteY)
    noteLbl:SetText(T('Коментар РЛу (до 150 B)'))
    local noteCounter = makeLabel(formPanel, 11, false, c.mutedText)
    noteCounter:SetPoint('TOPRIGHT', formPanel, 'TOPRIGHT', -12, noteY)
    noteCounter:SetText('0 / 150 B')

    local notePanel = CreateFrame('Frame', nil, formPanel)
    notePanel:SetSize(CARD_W - 24, 60)
    notePanel:SetPoint('TOPLEFT', formPanel, 'TOPLEFT', 12, noteY - 18)
    UIStyle.Panel(notePanel, 0, 0, CARD_W - 24, 60)

    local noteBox = CreateFrame('EditBox', nil, notePanel)
    noteBox:SetPoint('TOPLEFT', notePanel, 'TOPLEFT', 8, -6)
    noteBox:SetPoint('BOTTOMRIGHT', notePanel, 'BOTTOMRIGHT', -8, 6)
    noteBox:SetMultiLine(true)
    noteBox:SetAutoFocus(false)
    if UIStyle.Font then UIStyle.Font(noteBox, 12) end
    noteBox:SetTextColor(c.text[1], c.text[2], c.text[3])
    noteBox:SetScript('OnEnterPressed', function(self) self:ClearFocus() end)
    noteBox:SetScript('OnEscapePressed', function(self) self:ClearFocus() end)
    noteBox:SetScript('OnTextChanged', function(self)
        local raw = self:GetText() or ''
        local clean = Statics:TrimUtf8(raw, 150)
        if clean ~= raw and (raw:find('[\r\n]') or #raw > 150) then
            self:SetText(clean)
        end
        noteText = clean
        noteCounter:SetText(string.format('%d / 150 B', #clean))
    end)

    if s.open and filled >= s.size then
        local hint = makeLabel(formPanel, 11, false, c.brandGold)
        hint:SetPoint('BOTTOMLEFT', formPanel, 'BOTTOMLEFT', 12, 46)
        hint:SetWidth(CARD_W - 24)
        hint:SetJustifyH('LEFT')
        hint:SetText(string.format(T('Основний склад заповнено (%d/%d) — заявка піде в резерв / на заміну'), filled, s.size))
    end

    submitBtn = makeButton(formPanel, 'primary', { rounded = true })
    submitBtn:SetSize(210, 28)
    submitBtn:SetPoint('BOTTOMRIGHT', formPanel, 'BOTTOMRIGHT', -12, 12)
    updateSubmitState()
    submitBtn:SetScript('OnClick', function()
        local ok, err = Statics:SubmitApplication(s.id, {
            applicant = selectedChar.name,
            classFile = selectedChar.classFile,
            level = selectedChar.level,
            role = selectedRole,
            attendance = selectedAtt,
            note = noteText,
        })
        if ok then
            refreshUI()
        elseif err == 'rl_offline' or err == 'whisper_unavailable' then
            updateSubmitState()
        end
    end)

    -- Whisper RL button (hidden if own static)
    local me = Statics:GetPlayerIdentity()
    if s.rl ~= me then
        local wBtn = makeButton(formPanel, nil, { rounded = true })
        wBtn:SetSize(184, 28)
        wBtn:SetPoint('BOTTOMLEFT', formPanel, 'BOTTOMLEFT', 12, 12)
        local rlOnline = Statics:IsPlayerOnline(s.rl)
        wBtn:SetText(rlOnline and T('Шепнути РЛу') or T('Шепнути РЛу (офлайн)'))
        wBtn:SetEnabled(rlOnline)
        wBtn:SetScript('OnClick', function()
            local msg = string.format('/w %s %s «%s»...', s.rl, T('Привіт! Хочу приєднатись до статика'), s.name)
            if type(ChatFrame_OpenChat) == 'function' then
                ChatFrame_OpenChat(msg)
            elseif type(ChatFrame_SendTell) == 'function' then
                ChatFrame_SendTell(s.rl)
            end
        end)
    end

    scrollChild:SetHeight(math.max(math.abs(leftY) + 20, 480))
end

refreshUI = function()
    if not pageFrame or not scrollChild then return end
    clearDynamic()
    if currentView == 'author' then
        renderAuthor()
    elseif currentView == 'details' then
        renderDetails()
    else
        renderBrowse()
    end
end

function Statics:OpenStaticDetails(staticId)
    if type(staticId) ~= 'string' or staticId == '' then return end
    if not pageFrame then
        pendingDeepLinkId = staticId
        return
    end
    if self:GetStatic(staticId) then
        selectedStaticId = staticId
        currentView = 'details'
        refreshUI()
    end
end

local function createPage(parent)
    pageFrame = CreateFrame('Frame', nil, parent)
    pageFrame:SetSize(CONTENT_W + 24, 608)

    local topOffset = (OldKraken.UIHub and OldKraken.UIHub.geometry
        and (OldKraken.UIHub.geometry.titleHeight + OldKraken.UIHub.geometry.spacing)) or 47
    local scroll = CreateFrame('ScrollFrame', 'OldKrakenStaticsScroll', pageFrame, 'UIPanelScrollFrameTemplate')
    scroll:SetPoint('TOPLEFT', pageFrame, 'TOPLEFT', 0, -topOffset)
    scroll:SetPoint('BOTTOMRIGHT', pageFrame, 'BOTTOMRIGHT', -22, 0)
    if UIStyle.ScrollBar then
        UIStyle.ScrollBar(scroll)
    end

    scrollChild = CreateFrame('Frame', nil, scroll)
    scrollChild:SetWidth(CONTENT_W)
    scrollChild:SetHeight(560)
    scroll:SetScrollChild(scrollChild)

    pageFrame:SetScript('OnShow', function()
        Statics:RequestSync(false)
        if pendingDeepLinkId and Statics:GetStatic(pendingDeepLinkId) then
            selectedStaticId = pendingDeepLinkId
            currentView = 'details'
            pendingDeepLinkId = nil
        end
        refreshUI()
    end)

    pageFrame:SetScript('OnHide', function()
        stopCooldownTimer()
    end)

    if type(OldKraken.On) == 'function' then
        OldKraken:On('GUILD_STATICS_CHANGED', function()
            if pageFrame and pageFrame:IsShown() then
                refreshUI()
            end
        end)
    end

    refreshUI()
    return pageFrame
end

if OldKraken.UIHub and OldKraken.UIHub.RegisterPage then
    OldKraken.UIHub:RegisterPage('statics', 'Статики', '06', createPage)
end
