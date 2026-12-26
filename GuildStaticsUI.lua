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
local STYLE_COLORS = {
    progress = { 0.88, 0.69, 0.32 },
    casual = { 0.41, 0.86, 0.55 },
    hardcore = { 0.96, 0.46, 0.38 },
}
local ROLE_LABELS = { T = 'Танк', H = 'Лікар', D = 'DPS' }
local ROLE_COLORS = {
    T = { 0.42, 0.72, 0.96 },
    H = { 0.41, 0.86, 0.55 },
    D = { 0.94, 0.56, 0.42 },
}
local SIZE_OPTIONS = {
    { value = 40, short = '40 (Ony)', label = '40 — Лігво Оніксії (Ony)' },
    { value = 20, short = '20 (HS)', label = '20 — Вершина Гіджала (HS)' },
    { value = 10, short = '10 (BD / UBRS)', label = '10 — Курганні глибини / UBRS' },
}
local STYLE_OPTIONS = {
    { value = 'progress', label = 'Прогрес' },
    { value = 'casual', label = 'Казуал' },
    { value = 'hardcore', label = 'Хардкор' },
}
local TIME_OPTIONS = {}
for h = 0, 23 do
    TIME_OPTIONS[#TIME_OPTIONS + 1] = string.format('%02d:00', h)
    TIME_OPTIONS[#TIME_OPTIONS + 1] = string.format('%02d:30', h)
end
local DAYS_ORDER = { 'Пн', 'Вт', 'Ср', 'Чт', 'Пт', 'Сб', 'Нд' }
local function formatDays(days)
    if not days or #days == 0 then return '' end
    local out = {}
    for _, d in ipairs(days) do out[#out + 1] = T(d) end
    return table.concat(out, ', ')
end
local STATUS_LABELS = { pending = 'Очікує', accepted = 'Прийнято', rejected = 'Відхилено', declined = 'Відхилено', removed = 'Виключено' }

local function statusColor(status, c)
    if status == 'accepted' then return { 0.41, 0.86, 0.55 } end
    if status == 'rejected' or status == 'declined' then return { 1, 0.48, 0.43 } end
    if status == 'removed' then return c.mutedText end
    return c.brandGold
end
local ATTENDANCE_LABELS = { full = 'Стабільно всі дні', partial = 'Частково', reserve = 'Резерв / заміна' }

local CONTENT_W = 884
local CARD_W = 428
local CARD_H = 276
local CARD_GAP = 14

local pageFrame, scrollChild, listScroll, baseTopOffset, lastRenderedView, lastRenderedStaticId, refreshUI
local modeTabBrowse, modeTabAgents
local pageSyncTicker
local currentView = 'browse' -- 'browse' | 'author' | 'details' | 'rotation' | 'freeAgents' | 'freeAgentAuthor'
local rotationPresetIdx = 1
local rotationSelected = nil -- { zone, g, i }
local rotationAddingPreset = false
local rotationGhostFrame = nil
local rotationExportPopup = nil
local rotationDragState = nil

local makeLabel
local rotationRoleMenu = nil
local function closeRotationRoleMenu()
    if rotationRoleMenu then
        rotationRoleMenu:Hide()
        rotationRoleMenu._playerName = nil
    end
end

local function ensureRotationRoleMenu(hostParent)
    if rotationRoleMenu then
        rotationRoleMenu:SetParent(hostParent)
        if rotationRoleMenu.SetFrameStrata then rotationRoleMenu:SetFrameStrata('FULLSCREEN_DIALOG') end
        if rotationRoleMenu.SetFrameLevel then rotationRoleMenu:SetFrameLevel(150) end
        return rotationRoleMenu
    end
    local c = UIStyle.Colors
    local rowH = 22
    local width = 132
    local menu = CreateFrame('Frame', nil, hostParent)
    menu:SetSize(width, rowH * 4 + 8)
    if menu.SetFrameStrata then menu:SetFrameStrata('FULLSCREEN_DIALOG') end
    if menu.SetFrameLevel then menu:SetFrameLevel(150) end
    if menu.SetToplevel then menu:SetToplevel(true) end
    if menu.SetClampedToScreen then menu:SetClampedToScreen(true) end
    if menu.EnableMouse then menu:EnableMouse(true) end
    if UIStyle.PanelFrame then
        local bg = UIStyle.PanelFrame(menu, 'panelEdge')
        bg:SetAllPoints(menu)
        if bg.SetFrameLevel then bg:SetFrameLevel(149) end
    else
        UIStyle.Panel(menu, 0, 0, width, rowH * 4 + 8)
    end
    menu:Hide()
    menu._rows = {}
    for i = 1, 4 do
        local row = CreateFrame('Button', nil, menu)
        row:SetSize(width - 8, rowH)
        row:SetPoint('TOPLEFT', menu, 'TOPLEFT', 4, -4 - (i - 1) * rowH)
        if row.SetFrameLevel then row:SetFrameLevel(151) end
        local activeBg = row:CreateTexture(nil, 'BACKGROUND')
        activeBg:SetAllPoints(row)
        if activeBg.SetColorTexture then
            activeBg:SetColorTexture(c.brandGold[1], c.brandGold[2], c.brandGold[3], 0.14)
        end
        activeBg:Hide()
        local hl = row:CreateTexture(nil, 'HIGHLIGHT')
        hl:SetAllPoints(row)
        if hl.SetColorTexture then
            hl:SetColorTexture(c.primaryButton[1], c.primaryButton[2], c.primaryButton[3], 0.25)
        end
        row:SetHighlightTexture(hl)
        local lbl = makeLabel(row, 12, false, c.text)
        lbl:SetPoint('LEFT', row, 'LEFT', 8, 0)
        lbl:SetPoint('RIGHT', row, 'RIGHT', -6, 0)
        lbl:SetJustifyH('LEFT')
        row.activeBg = activeBg
        row.lbl = lbl
        row:SetScript('OnClick', function(self)
            local cb = menu._onSelect
            local val = self._val
            closeRotationRoleMenu()
            if cb then cb(val) end
        end)
        menu._rows[i] = row
    end
    rotationRoleMenu = menu
    return menu
end

local function stopRotationDrag()
    closeRotationRoleMenu()
    rotationDragState = nil
    if rotationGhostFrame then
        if rotationGhostFrame.SetScript then
            rotationGhostFrame:SetScript('OnUpdate', nil)
        end
        if rotationGhostFrame.Hide then
            rotationGhostFrame:Hide()
        end
    end
end
local selectedStaticId = nil
local pendingDeepLinkId = nil
local showMyApps = false
local showFaInvites = false
local filters = { openOnly = true, role = nil } -- role: nil | 'T' | 'H' | 'D'
local faFilters = { role = nil, onlineOnly = false }
local faDraft = nil
local inviteModal = nil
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

local function colorWrap(text, col)
    if not col then return tostring(text or '') end
    local hex = string.format('ff%02x%02x%02x',
        math.floor((col[1] or 1) * 255),
        math.floor((col[2] or 1) * 255),
        math.floor((col[3] or 1) * 255))
    return '|c' .. hex .. tostring(text or '') .. '|r'
end

local function getRosterCounts(s)
    if Statics and type(Statics.GetRosterCounts) == 'function' then
        return Statics:GetRosterCounts(s)
    end
    local roster = type(s) == 'table' and type(s.roster) == 'table' and s.roster or {}
    local mainCount, reserveCount = 0, 0
    for _, m in ipairs(roster) do
        if m.reserve == true then reserveCount = reserveCount + 1 else mainCount = mainCount + 1 end
    end
    return mainCount, reserveCount, mainCount + reserveCount
end

local function reportStaticError(err)
    if not OldKraken.PrintError then return end
    if err == 'too_large' then
        OldKraken:PrintError(T('Розмір даних статика перевищує ліміт мережевого пакета (2560 B).'))
    elseif err == 'main_full' then
        OldKraken:PrintError(T('Основний склад статика вже заповнений — спочатку переведіть когось у резерв або звільніть місце.'))
    elseif err then
        OldKraken:PrintError(T('Не вдалося виконати дію: ') .. tostring(err))
    end
end

makeLabel = function(parent, size, bold, color)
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

local LOOT_PRESETS = { 'MS > OS', 'SR > MS > OS', 'EPGP', 'GDKP', 'Loot Council', 'Free Roll' }

local function setBtnEnabled(btn, enabled)
    if not btn then return end
    if btn.SetEnabled then btn:SetEnabled(enabled and true or false) end
    if btn.SetAlpha then btn:SetAlpha(enabled and 1 or 0.45) end
end

local function openWhisperTo(targetName, text)
    if type(targetName) ~= 'string' or targetName == '' then return end
    local msg = text and string.format('/w %s %s', targetName, text) or ('/w ' .. targetName .. ' ')
    if type(ChatFrame_OpenChat) == 'function' then
        ChatFrame_OpenChat(msg)
    elseif type(ChatFrame_SendTell) == 'function' then
        ChatFrame_SendTell(targetName)
    end
end

local function attachOnlineDot(parent, name, xOffset)
    local dot = parent:CreateTexture(nil, 'ARTWORK')
    dot:SetSize(9, 9)
    dot:SetPoint('LEFT', parent, 'LEFT', xOffset or 10, 0)
    dot:SetTexture(Statics:IsPlayerOnline(name) and ONLINE_TEX or OFFLINE_TEX)
    return dot
end

local function tintBorder(frame, col, alpha)
    if frame and type(frame.borderEdges) == 'table' then
        for _, edge in ipairs(frame.borderEdges) do
            if edge and edge.SetColorTexture then
                edge:SetColorTexture(col[1], col[2], col[3], alpha or col[4] or 0.65)
            end
        end
    end
end

local function makeDivider(parent, width, color, height)
    local line = parent:CreateTexture(nil, 'ARTWORK')
    line:SetSize(width or CONTENT_W, height or 1)
    if type(line.SetSnapToPixelGrid) == 'function' then
        line:SetSnapToPixelGrid(false)
    end
    if type(line.SetTexelSnappingBias) == 'function' then
        line:SetTexelSnappingBias(0)
    end
    local col = color or UIStyle.Colors.brandGold or { 0.88, 0.69, 0.32, 0.45 }
    if line.SetColorTexture then
        line:SetColorTexture(col[1], col[2], col[3], col[4] or 0.45)
    end
    return line
end

local function attachGoldChevron(btn)
    local c = UIStyle.Colors
    local widths = { 7, 5, 3, 1 }
    local offsets = { 2, 1, 0, -1 }
    for idx = 1, 4 do
        local bar = btn:CreateTexture(nil, 'OVERLAY')
        bar:SetSize(widths[idx], 1)
        bar:SetPoint('CENTER', btn, 'RIGHT', -11, offsets[idx])
        if bar.SetColorTexture then
            bar:SetColorTexture(c.brandGold[1], c.brandGold[2], c.brandGold[3], 1)
        end
    end
end

local function makeSelectButton(parent, w, h)
    local btn = makeButton(parent, nil)
    btn:SetSize(w, h)
    attachGoldChevron(btn)
    return btn
end

local function makeBackButton(parent, onClick)
    local c = UIStyle.Colors
    local btn = makeButton(parent, nil)
    btn:SetSize(116, 22)
    btn:SetPoint('TOPRIGHT', parent, 'TOPRIGHT', -12, -7)
    btn:SetText(T('← До вітрини'))
    tintBorder(btn, c.brandGold, 0.55)
    local fs = type(btn.GetFontString) == 'function' and btn:GetFontString()
    if type(fs) == 'table' and type(fs.SetTextColor) == 'function' then
        fs:SetTextColor(c.brandGold[1], c.brandGold[2], c.brandGold[3])
    end
    btn:SetScript('OnClick', onClick)
    return btn
end

local function buildFlatMenu(hostParent, anchor, width, items, getSelected, onSelect, cols, openMenus)
    local c = UIStyle.Colors
    cols = cols or 1
    local rowH = 22
    local rowsPerCol = math.ceil(#items / cols)
    local cellW = math.floor((width - 8) / cols)
    local menu = CreateFrame('Frame', nil, hostParent)
    menu:SetSize(width, rowsPerCol * rowH + 8)
    menu:SetPoint('TOPLEFT', anchor, 'BOTTOMLEFT', 0, -2)
    if menu.SetFrameStrata then menu:SetFrameStrata('DIALOG') end
    if menu.SetToplevel then menu:SetToplevel(true) end
    UIStyle.Panel(menu, 0, 0, width, rowsPerCol * rowH + 8)
    menu:Hide()
    if openMenus then openMenus[#openMenus + 1] = menu end

    local rows = {}
    local function syncActive()
        local cur = getSelected()
        for _, r in ipairs(rows) do
            local active = (r.val == cur)
            if r.activeBg then
                if active then r.activeBg:Show() else r.activeBg:Hide() end
            end
            if r.lbl then
                local col = active and c.brandGold or c.text
                r.lbl:SetTextColor(col[1], col[2], col[3])
            end
        end
    end

    for idx, it in ipairs(items) do
        local val = type(it) == 'table' and it.value or it
        local text = type(it) == 'table' and T(it.label) or tostring(it)
        local colIdx = math.floor((idx - 1) / rowsPerCol)
        local rowIdx = (idx - 1) % rowsPerCol
        local row = CreateFrame('Button', nil, menu)
        row:SetSize(cellW, rowH)
        row:SetPoint('TOPLEFT', menu, 'TOPLEFT', 4 + colIdx * cellW, -4 - rowIdx * rowH)

        local activeBg = row:CreateTexture(nil, 'BACKGROUND')
        activeBg:SetAllPoints(row)
        if activeBg.SetColorTexture then
            activeBg:SetColorTexture(c.brandGold[1], c.brandGold[2], c.brandGold[3], 0.14)
        end
        activeBg:Hide()

        local hl = row:CreateTexture(nil, 'HIGHLIGHT')
        hl:SetAllPoints(row)
        if hl.SetColorTexture then
            hl:SetColorTexture(c.primaryButton[1], c.primaryButton[2], c.primaryButton[3], 0.25)
        end
        row:SetHighlightTexture(hl)

        local lbl = makeLabel(row, 12, false, c.text)
        lbl:SetPoint('LEFT', row, 'LEFT', cols > 1 and 6 or 8, 0)
        lbl:SetPoint('RIGHT', row, 'RIGHT', -6, 0)
        lbl:SetJustifyH(cols > 1 and 'CENTER' or 'LEFT')
        lbl:SetText(text)

        row.val = val
        row.activeBg = activeBg
        row.lbl = lbl
        rows[#rows + 1] = row

        row:SetScript('OnClick', function()
            menu:Hide()
            onSelect(val, it)
        end)
    end

    menu:SetScript('OnShow', syncActive)
    return menu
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
        armoryDialog:SetSize(560, 128)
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

        local box = CreateFrame('EditBox', nil, armoryDialog, 'InputBoxTemplate')
        UIStyle.Input(box)
        box:SetSize(528, 30)
        box:SetPoint('CENTER', armoryDialog, 'CENTER', 0, -6)
        box:SetAutoFocus(true)
        box:SetScript('OnEscapePressed', function() armoryDialog:Hide() end)
        box:SetScript('OnEnterPressed', function() armoryDialog:Hide() end)
        box:SetScript('OnKeyUp', function(_, key)
            if key == 'C' and type(IsControlKeyDown) == 'function' and IsControlKeyDown() then
                armoryDialog:Hide()
            end
        end)
        armoryDialog.box = box
    end
    armoryDialog.title:SetText(string.format(T('Armory — %s (Ctrl+C для копіювання)'), tostring(charName or '')))
    armoryDialog.box:SetText(url)
    armoryDialog:Show()
    if armoryDialog.box.SetCursorPosition then armoryDialog.box:SetCursorPosition(0) end
    if armoryDialog.box.SetFocus then armoryDialog.box:SetFocus() end
    if armoryDialog.box.HighlightText then armoryDialog.box:HighlightText() end
end

local function makeRecessedBox(parent)
    local box = CreateFrame('Frame', nil, parent)
    local bg = box:CreateTexture(nil, 'BACKGROUND')
    bg:SetAllPoints(box)
    if bg.SetColorTexture then
        bg:SetColorTexture(0.025, 0.032, 0.048, 0.85)
    else
        bg:SetTexture(0.025, 0.032, 0.048, 0.85)
    end
    return box
end

local function makeArmoryButton(parent, charName)
    local c = UIStyle.Colors
    local btn = makeButton(parent, nil, { rounded = true })
    btn:SetSize(22, 22)
    btn:SetText('A')
    local fs = btn.GetFontString and btn:GetFontString()
    if fs then
        if UIStyle.Font then UIStyle.Font(fs, 12, true) end
        if fs.ClearAllPoints then
            fs:ClearAllPoints()
            fs:SetPoint('CENTER', btn, 'CENTER', 1, 0)
        end
        fs:SetTextColor(c.mutedText[1], c.mutedText[2], c.mutedText[3])
    end
    btn:SetScript('OnEnter', function(self)
        if fs then fs:SetTextColor(c.brandGold[1], c.brandGold[2], c.brandGold[3]) end
        if GameTooltip then
            GameTooltip:SetOwner(self, 'ANCHOR_TOP')
            GameTooltip:SetText('Armory')
            GameTooltip:Show()
            if OldKraken.UIStyle and type(OldKraken.UIStyle.ApplyTooltipFont) == 'function' then OldKraken.UIStyle.ApplyTooltipFont(GameTooltip) end
        end
    end)
    btn:SetScript('OnLeave', function()
        if fs then fs:SetTextColor(c.mutedText[1], c.mutedText[2], c.mutedText[3]) end
        if GameTooltip then GameTooltip:Hide() end
    end)
    btn:SetScript('OnClick', function() showArmoryDialog(charName) end)
    return btn
end

local function classLabel(classFile)
    if type(LOCALIZED_CLASS_NAMES_MALE) == 'table' and classFile and LOCALIZED_CLASS_NAMES_MALE[classFile] then
        return LOCALIZED_CLASS_NAMES_MALE[classFile]
    end
    if type(classFile) == 'string' and classFile ~= '' then
        return classFile:sub(1, 1):upper() .. classFile:sub(2):lower()
    end
    return ''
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

local function createStaticCard(parent, s, x, y, onAction, previewMode, opts)
    local c = UIStyle.Colors
    local hasDesc = type(s.desc) == 'string' and s.desc ~= ''
    local cardH = (opts and opts.height) or ((opts and opts.compact and not hasDesc) and 210 or CARD_H)
    local card = CreateFrame('Frame', nil, parent)
    card:SetSize(CARD_W, cardH)
    card:SetPoint('TOPLEFT', parent, 'TOPLEFT', x, y)
    UIStyle.Panel(card, 0, 0, CARD_W, cardH)

    local title = makeLabel(card, 15, true, c.text)
    title:SetPoint('TOPLEFT', card, 'TOPLEFT', 12, -10)
    title:SetWidth(300)
    title:SetJustifyH('LEFT')
    title:SetText(s.name ~= '' and s.name or T('Назва статика'))

    local styleCol = STYLE_COLORS[s.style] or c.brandGold
    local sizeBadgeFrame
    if type(UIStyle.PillBadge) == 'function' then
        sizeBadgeFrame = UIStyle.PillBadge(card, T(STYLE_LABELS[s.style] or 'Прогрес'), 'neutral', {
            width = 84, height = 22, fontSize = 11, bold = true, rounded = true,
            customColors = { neutral = {styleCol[1], styleCol[2], styleCol[3], 1} },
        })
        if type(sizeBadgeFrame.fillParts) == 'table' then
            for _, t in ipairs(sizeBadgeFrame.fillParts) do t:SetVertexColor(styleCol[1], styleCol[2], styleCol[3], 0.12) end
        end
        if type(sizeBadgeFrame.ringParts) == 'table' then
            for _, t in ipairs(sizeBadgeFrame.ringParts) do t:SetVertexColor(styleCol[1], styleCol[2], styleCol[3], 0.50) end
        end
    else
        sizeBadgeFrame = UIStyle.PanelFrame(card, 'panelEdge')
        sizeBadgeFrame:SetSize(84, 22)
        tintBorder(sizeBadgeFrame, styleCol, 0.35)
        local sizeBadge = makeLabel(sizeBadgeFrame, 11, true, styleCol)
        sizeBadge:SetPoint('CENTER')
        sizeBadge:SetText(T(STYLE_LABELS[s.style] or 'Прогрес'))
    end
    sizeBadgeFrame:SetPoint('TOPRIGHT', card, 'TOPRIGHT', -12, -10)

    local rlPrefix = makeLabel(card, 12, false, c.mutedText)
    rlPrefix:SetPoint('TOPLEFT', title, 'BOTTOMLEFT', 0, -5)
    rlPrefix:SetText(T('РЛ:'))

    local dot = card:CreateTexture(nil, 'ARTWORK')
    dot:SetSize(9, 9)
    dot:SetPoint('LEFT', rlPrefix, 'RIGHT', 6, 0)
    local rlOnline = (previewMode and not (opts and opts.compact)) or Statics:IsPlayerOnline(s.rl)
    dot:SetTexture(rlOnline and ONLINE_TEX or OFFLINE_TEX)

    local mainCount, reserveCount = getRosterCounts(s)
    local filled = mainCount
    local size = tonumber(s.size) or 20
    local rosterSummary = string.format('%d / %d', filled, size)
    if reserveCount > 0 then
        rosterSummary = rosterSummary .. ' ' .. colorWrap(string.format('(+%d)', reserveCount), c.brandGold)
    end
    local rlText = makeLabel(card, 12, false, c.mutedText)
    rlText:SetPoint('LEFT', dot, 'RIGHT', 6, 0)
    rlText:SetText(string.format('%s · %d ppl', tostring(s.rl or ''), size) .. (s.relayed and (' · ' .. T('неперевірена копія')) or ''))

    -- Structured metadata panel (Schedule / Loot / Roster)
    local metaPanel = makeRecessedBox(card)
    metaPanel:SetSize(CARD_W - 24, 64)
    metaPanel:SetPoint('TOPLEFT', card, 'TOPLEFT', 12, -52)

    local daysText = formatDays(s.days)
    local schedValText = string.format('%s · %s–%s', daysText ~= '' and daysText or '—', s.timeStart or '20:00', s.timeEnd or '23:00')
    local metaRows = {
        { T('Розклад:'), schedValText },
        { T('Лут:'), s.loot or 'MS > OS' },
        { T('Склад:'), rosterSummary },
    }
    for idx, mr in ipairs(metaRows) do
        local ry = -8 - (idx - 1) * 18
        local kLbl = makeLabel(metaPanel, 11, false, c.mutedText)
        kLbl:SetPoint('TOPLEFT', metaPanel, 'TOPLEFT', 10, ry)
        kLbl:SetText(mr[1])

        local vLbl = makeLabel(metaPanel, 11, false, c.text)
        vLbl:SetPoint('TOPRIGHT', metaPanel, 'TOPRIGHT', -10, ry)
        vLbl:SetJustifyH('RIGHT')
        vLbl:SetText(mr[2])
    end

    local slotsHdr = makeLabel(card, 11, false, c.mutedText)
    slotsHdr:SetPoint('TOPLEFT', card, 'TOPLEFT', 12, -122)
    slotsHdr:SetText(T('Вільні слоти'))

    local needs = s.needs or { T = 0, H = 0, D = 0 }
    local rx = 12
    for _, roleKey in ipairs({ 'T', 'H', 'D' }) do
        local cnt = tonumber(needs[roleKey]) or 0
        local rc = cnt > 0 and (ROLE_COLORS[roleKey] or c.text) or c.mutedText
        local pill
        if UIStyle.Chip then
            pill = UIStyle.Chip(card, '', { width = 78, height = 22, center = true, rounded = true })
            pill:EnableMouse(false)
            if type(pill.bg) == 'table' and pill.bg.SetVertexColor then
                if cnt > 0 then
                    pill.bg:SetVertexColor(rc[1] * 0.24, rc[2] * 0.24, rc[3] * 0.24, 0.96)
                else
                    pill.bg:SetVertexColor(0.06, 0.08, 0.11, 0.85)
                end
            end
            if type(pill.edge) == 'table' and pill.edge.SetVertexColor then
                pill.edge:SetVertexColor(rc[1], rc[2], rc[3], cnt > 0 and 0.78 or 0.30)
            end
            local rHex = string.format('%02x%02x%02x', math.floor(rc[1] * 255), math.floor(rc[2] * 255), math.floor(rc[3] * 255))
            local numPart = cnt > 0 and ('|cffffffff' .. cnt .. '|r') or tostring(cnt)
            pill:SetText(string.format('|cff%s%s:|r %s', rHex, T(ROLE_LABELS[roleKey]), numPart))
        else
            pill = UIStyle.PanelFrame(card, 'panelEdge')
            pill:SetSize(78, 22)
            tintBorder(pill, rc, cnt > 0 and 0.35 or 0.18)
            local pText = makeLabel(pill, 11, cnt > 0, rc)
            pText:SetPoint('CENTER')
            pText:SetText(T(ROLE_LABELS[roleKey]) .. ': ' .. cnt)
        end
        pill:SetPoint('TOPLEFT', card, 'TOPLEFT', rx, -138)
        rx = rx + 84
    end

    if hasDesc or cardH > 210 then
        local descPanel = makeRecessedBox(card)
        descPanel:SetPoint('TOPLEFT', card, 'TOPLEFT', 12, -168)
        descPanel:SetPoint('BOTTOMRIGHT', card, 'BOTTOMRIGHT', -12, 46)
        local descColor = hasDesc and c.mutedText or { c.mutedText[1], c.mutedText[2], c.mutedText[3], 0.45 }
        local desc = makeLabel(descPanel, 12, false, descColor)
        desc:SetPoint('TOPLEFT', descPanel, 'TOPLEFT', 8, -7)
        desc:SetPoint('BOTTOMRIGHT', descPanel, 'BOTTOMRIGHT', -8, 7)
        desc:SetJustifyH('LEFT')
        desc:SetJustifyV('TOP')
        if desc.SetWordWrap then desc:SetWordWrap(true) end
        desc:SetText(hasDesc and s.desc or T('Опис не додано.'))
    end

    local footerLine = makeDivider(card, CARD_W - 24, { c.brandGold[1], c.brandGold[2], c.brandGold[3], 0.30 })
    footerLine:SetPoint('BOTTOMLEFT', card, 'BOTTOMLEFT', 12, 38)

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
    statusLbl:SetPoint('BOTTOMLEFT', card, 'BOTTOMLEFT', 12, 12)
    statusLbl:SetText(statusText)

    if not previewMode then
        local me = Statics:GetPlayerIdentity()
        local isOwner = (s.rl == me)
        local btn = makeButton(card, (isOwner or s.open) and 'primary' or nil, { rounded = true })
        btn:SetSize(136, 26)
        btn:SetPoint('BOTTOMRIGHT', card, 'BOTTOMRIGHT', -12, 7)
        if isOwner then
            local pendingCnt = Statics:GetPendingInboxCount(s.id)
            if pendingCnt > 0 then
                btn:SetText(string.format('%s |cffe0b052(%d)|r', T('Керувати'), pendingCnt))
            else
                btn:SetText(T('Керувати'))
            end
            local rotCardBtn = makeButton(card, nil, { rounded = true })
            rotCardBtn:SetSize(82, 26)
            rotCardBtn:SetPoint('RIGHT', btn, 'LEFT', -6, 0)
            rotCardBtn:SetText(T('Ротація'))
            rotCardBtn:SetScript('OnClick', function()
                if type(Statics.OpenRotation) == 'function' then
                    Statics:OpenRotation(s.id)
                end
            end)
        elseif s.open then
            btn:SetText(T('Деталі / Заявка'))
        else
            btn:SetText(T('Склад'))
        end
        btn:SetScript('OnClick', function() onAction(s, isOwner) end)
    end

    return card, cardH
end

-- Screen state holders
local dynamicWidgets = {}
local function clearDynamic()
    stopCooldownTimer()
    stopRotationDrag()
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

    -- Filter bar panel (pinned above the scroll area, framed like GuildRoster)
    local filterBar = track(CreateFrame('Frame', nil, pageFrame))
    filterBar:SetSize(CONTENT_W, 44)
    filterBar:SetPoint('TOPLEFT', pageFrame, 'TOPLEFT', 0, -((baseTopOffset or 47) + 2))
    UIStyle.Panel(filterBar, 0, 0, CONTENT_W, 44)

    local filterLbl = makeLabel(filterBar, 12, false, c.mutedText)
    filterLbl:SetPoint('LEFT', filterBar, 'LEFT', 12, 0)
    filterLbl:SetText(T('Фільтр:'))

    local openBtn = makeButton(filterBar, false)
    openBtn:SetSize(124, 28)
    openBtn:SetPoint('LEFT', filterLbl, 'RIGHT', 8, 0)
    stylePillButton(openBtn, filters.openOnly)
    openBtn:SetText(T('Відкритий набір'))
    openBtn:SetScript('OnClick', function()
        filters.openOnly = not filters.openOnly
        refreshUI()
    end)

    local FILTER_ROLE_LABELS = { T = 'Потрібен танк', H = 'Потрібен лікар', D = 'Потрібен DPS' }
    local rx = 194
    for _, rKey in ipairs({ 'T', 'H', 'D' }) do
        local w = rKey == 'T' and 112 or 104
        local rBtn = makeButton(filterBar, false)
        rBtn:SetSize(w, 28)
        rBtn:SetPoint('LEFT', filterBar, 'LEFT', rx, 0)
        stylePillButton(rBtn, filters.role == rKey)
        rBtn:SetText(T(FILTER_ROLE_LABELS[rKey]))
        rBtn:SetScript('OnClick', function()
            if filters.role == rKey then
                filters.role = nil
            else
                filters.role = rKey
            end
            refreshUI()
        end)
        rx = rx + w + 6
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

    local cursorY = 0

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
                charLbl:SetText(string.format('%s (%s)', coloredName(app.applicant, app.classFile), T(ROLE_LABELS[app.role] or 'DPS')))

                local stColor = statusColor(app.status, c)
                local stLbl = makeLabel(appsPanel, 12, true, stColor)
                stLbl:SetPoint('TOPRIGHT', appsPanel, 'TOPRIGHT', -114, rowY - 4)
                stLbl:SetText(T(STATUS_LABELS[app.status] or 'Очікує'))

                local actionBtn = makeButton(appsPanel, nil, { rounded = true })
                actionBtn:SetSize(92, 22)
                actionBtn:SetPoint('TOPRIGHT', appsPanel, 'TOPRIGHT', -12, rowY)
                if app.status == 'pending' then
                    actionBtn:SetText(T('Відкликати'))
                    actionBtn:SetScript('OnClick', function()
                        Statics:WithdrawMyApplication(app.staticId, app.applicant)
                        refreshUI()
                    end)
                else
                    actionBtn:SetText(T('Прибрати'))
                    actionBtn:SetScript('OnClick', function()
                        Statics:DismissMyApplication(app.staticId, app.applicant)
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

    for rowStart = 1, #list, 2 do
        local s1 = list[rowStart]
        local s2 = list[rowStart + 1]
        local rowHasDesc = (type(s1.desc) == 'string' and s1.desc ~= '')
            or (s2 and type(s2.desc) == 'string' and s2.desc ~= '')
        local rowH = rowHasDesc and CARD_H or 210
        local onCardAction = function(item, isOwner)
            selectedStaticId = item.id
            currentView = isOwner and 'author' or 'details'
            refreshUI()
        end
        track(createStaticCard(scrollChild, s1, 0, cursorY, onCardAction, false, { height = rowH }))
        if s2 then
            track(createStaticCard(scrollChild, s2, CARD_W + CARD_GAP, cursorY, onCardAction, false, { height = rowH }))
        end
        cursorY = cursorY - rowH - CARD_GAP
    end

    scrollChild:SetHeight(math.abs(cursorY) + 20)
end

local function renderAuthor()
    local c = UIStyle.Colors
    local editing = selectedStaticId and Statics:GetStatic(selectedStaticId) or nil
    local me = Statics:GetPlayerIdentity() or ''

    local rlRole = 'D'
    if OldKraken.GroupFinder and type(OldKraken.GroupFinder.PreferredRole) == 'function' then
        local pref = OldKraken.GroupFinder:PreferredRole()
        if pref == 'tank' then
            rlRole = 'T'
        elseif pref == 'healer' then
            rlRole = 'H'
        end
    end
    local rlClassFile
    if type(UnitClass) == 'function' then
        local _, cls = UnitClass('player')
        rlClassFile = cls
    end
    if not rlClassFile or rlClassFile == '' then
        rlClassFile = 'WARRIOR'
    end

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
        roster = me ~= '' and { { name = me, classFile = rlClassFile, role = rlRole } } or {},
    }
    if editing then
        for _, d in ipairs(editing.days or {}) do draft.days[#draft.days + 1] = d end
    elseif #draft.roster > 0 and (draft.needs[rlRole] or 0) > 0 then
        draft.needs[rlRole] = draft.needs[rlRole] - 1
    end

    local dirty = not editing

    -- Left column (form + roster)
    local leftW = 436
    local formH = 446
    local formPanel = track(CreateFrame('Frame', nil, scrollChild))
    formPanel:SetSize(leftW, formH)
    formPanel:SetPoint('TOPLEFT', scrollChild, 'TOPLEFT', 0, -8)
    UIStyle.Panel(formPanel, 0, 0, leftW, formH)

    local backBtn = makeBackButton(formPanel, function()
        currentView = 'browse'
        refreshUI()
    end)

    local hdr = makeLabel(formPanel, 15, true, c.brandGold)
    hdr:SetPoint('TOPLEFT', formPanel, 'TOPLEFT', 12, -10)
    hdr:SetPoint('RIGHT', backBtn, 'LEFT', -8, 0)
    hdr:SetJustifyH('LEFT')
    hdr:SetText(editing and (T('Редагування: ') .. editing.name) or T('Новий статик'))

    local hdrLine = makeDivider(formPanel, leftW - 24, { c.brandGold[1], c.brandGold[2], c.brandGold[3], 0.45 })
    hdrLine:SetPoint('TOPLEFT', formPanel, 'TOPLEFT', 12, -32)

    local saveBtn, announceBtn, previewCardHolder, updateAnnounceBtn

    local function updateSaveState()
        if saveBtn then
            if editing then
                setBtnEnabled(saveBtn, dirty)
            else
                setBtnEnabled(saveBtn, true)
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
        if updateAnnounceBtn then updateAnnounceBtn() end
        refreshPreview()
    end

    local rosterCntRef
    local function updateRosterHeader()
        if rosterCntRef then
            local mainCount, reserveCount = getRosterCounts(draft)
            local sz = tonumber(draft.size) or 20
            local summary = string.format('%d / %d', mainCount, sz)
            if reserveCount > 0 then
                summary = summary .. ' ' .. colorWrap(string.format('(+%d)', reserveCount), c.brandGold)
            end
            rosterCntRef:SetText(summary)
        end
    end

    local function makeEditBox(parent, w, h, insetsX)
        local box = CreateFrame('EditBox', nil, parent, 'InputBoxTemplate')
        UIStyle.Input(box)
        box:SetSize(w, h)
        if insetsX and box.SetTextInsets then
            box:SetTextInsets(insetsX, insetsX, 0, 0)
        end
        box:SetAutoFocus(false)
        box:SetScript('OnEscapePressed', function(self) self:ClearFocus() end)
        return box
    end

    local openMenus = {}
    local function closeAllMenus(except)
        for _, m in ipairs(openMenus) do
            if m ~= except and m.IsShown and m:IsShown() then
                m:Hide()
            end
        end
    end

    -- Row 1: Name + RL info
    local nameLbl = makeLabel(formPanel, 12, false, c.mutedText)
    nameLbl:SetPoint('TOPLEFT', formPanel, 'TOPLEFT', 12, -40)
    nameLbl:SetText(T('Назва'))
    local nameBox = makeEditBox(formPanel, 272, 26, 8)
    nameBox:SetPoint('TOPLEFT', formPanel, 'TOPLEFT', 12, -58)
    nameBox:SetMaxBytes(60)
    nameBox:SetText(draft.name)
    nameBox:SetScript('OnTextChanged', function(self)
        local txt = self:GetText() or ''
        if txt == draft.name then return end
        draft.name = txt
        markDirty()
    end)

    local rlLbl = makeLabel(formPanel, 12, false, c.mutedText)
    rlLbl:SetPoint('TOPLEFT', formPanel, 'TOPLEFT', 296, -40)
    rlLbl:SetText(T('Рейд-лідер'))
    local rlBox = UIStyle.PanelFrame(formPanel, 'panelEdge')
    rlBox:SetSize(128, 26)
    rlBox:SetPoint('TOPLEFT', formPanel, 'TOPLEFT', 296, -58)
    local rlVal = makeLabel(rlBox, 12, false, c.text)
    rlVal:SetPoint('LEFT', rlBox, 'LEFT', 8, 0)
    rlVal:SetPoint('RIGHT', rlBox, 'RIGHT', -8, 0)
    rlVal:SetJustifyH('LEFT')
    rlVal:SetText(draft.rl or '')

    -- Row 2: Format dropdown + Style dropdown + Loot pure dropdown (all rectangular, gold chevron)
    local sizeLbl = makeLabel(formPanel, 12, false, c.mutedText)
    sizeLbl:SetPoint('TOPLEFT', formPanel, 'TOPLEFT', 12, -92)
    sizeLbl:SetText(T('Формат'))

    local function sizeShortLabel(sz)
        for _, opt in ipairs(SIZE_OPTIONS) do
            if opt.value == sz then return T(opt.short) end
        end
        return tostring(sz)
    end

    local sizeDropBtn = makeSelectButton(formPanel, 146, 26)
    sizeDropBtn:SetPoint('TOPLEFT', formPanel, 'TOPLEFT', 12, -110)
    local sizeDropLbl = makeLabel(sizeDropBtn, 12, false, c.text)
    sizeDropLbl:SetPoint('LEFT', sizeDropBtn, 'LEFT', 8, 0)
    sizeDropLbl:SetPoint('RIGHT', sizeDropBtn, 'RIGHT', -22, 0)
    sizeDropLbl:SetJustifyH('LEFT')
    sizeDropLbl:SetText(sizeShortLabel(draft.size))

    local roleSyncers = {}
    local needsLbl
    local function updateNeedsLabel()
        if not needsLbl then return end
        local sz = tonumber(draft.size) or 20
        local mainCount = getRosterCounts(draft)
        if mainCount >= sz then
            needsLbl:SetText(T('Потреба в ролях (резерв)'))
        else
            needsLbl:SetText(T('Потреба в ролях (Т / Х / Д)'))
        end
    end

    local function maxNeedsBudget()
        return math.max(0, tonumber(draft.size) or 20)
    end

    local function clampNeedsToSize()
        local budget = maxNeedsBudget()
        local total = (draft.needs.T or 0) + (draft.needs.H or 0) + (draft.needs.D or 0)
        if total > budget then
            local excess = total - budget
            for _, k in ipairs({ 'D', 'H', 'T' }) do
                if excess <= 0 then break end
                local cur = draft.needs[k] or 0
                if cur > 0 then
                    local take = math.min(cur, excess)
                    draft.needs[k] = cur - take
                    excess = excess - take
                end
            end
        end
        for _, k in ipairs({ 'T', 'H', 'D' }) do
            if roleSyncers[k] then roleSyncers[k]() end
        end
        updateNeedsLabel()
    end

    local sizeMenu = buildFlatMenu(formPanel, sizeDropBtn, 224, SIZE_OPTIONS, function() return draft.size end, function(val)
        if draft.size ~= val then
            draft.size = val
            sizeDropLbl:SetText(sizeShortLabel(val))
            clampNeedsToSize()
            updateRosterHeader()
            markDirty()
        end
    end, 1, openMenus)
    sizeDropBtn:SetScript('OnClick', function()
        local show = not sizeMenu:IsShown()
        closeAllMenus(sizeMenu)
        if show then sizeMenu:Show() else sizeMenu:Hide() end
    end)

    local styleLbl = makeLabel(formPanel, 12, false, c.mutedText)
    styleLbl:SetPoint('TOPLEFT', formPanel, 'TOPLEFT', 166, -92)
    styleLbl:SetText(T('Стиль'))

    local styleDropBtn = makeSelectButton(formPanel, 112, 26)
    styleDropBtn:SetPoint('TOPLEFT', formPanel, 'TOPLEFT', 166, -110)
    local styleDropLbl = makeLabel(styleDropBtn, 12, false, STYLE_COLORS[draft.style] or c.text)
    styleDropLbl:SetPoint('LEFT', styleDropBtn, 'LEFT', 8, 0)
    styleDropLbl:SetPoint('RIGHT', styleDropBtn, 'RIGHT', -22, 0)
    styleDropLbl:SetJustifyH('LEFT')
    styleDropLbl:SetText(T(STYLE_LABELS[draft.style] or 'Прогрес'))

    local styleMenu = buildFlatMenu(formPanel, styleDropBtn, 130, STYLE_OPTIONS, function() return draft.style end, function(val)
        if draft.style ~= val then
            draft.style = val
            styleDropLbl:SetText(T(STYLE_LABELS[val] or 'Прогрес'))
            local sc = STYLE_COLORS[val] or c.text
            styleDropLbl:SetTextColor(sc[1], sc[2], sc[3])
            markDirty()
        end
    end, 1, openMenus)
    styleDropBtn:SetScript('OnClick', function()
        local show = not styleMenu:IsShown()
        closeAllMenus(styleMenu)
        if show then styleMenu:Show() else styleMenu:Hide() end
    end)

    local lootLbl = makeLabel(formPanel, 12, false, c.mutedText)
    lootLbl:SetPoint('TOPLEFT', formPanel, 'TOPLEFT', 286, -92)
    lootLbl:SetText(T('Лут'))

    local lootDropBtn = makeSelectButton(formPanel, 138, 26)
    lootDropBtn:SetPoint('TOPLEFT', formPanel, 'TOPLEFT', 286, -110)
    local lootDropLbl = makeLabel(lootDropBtn, 12, false, c.text)
    lootDropLbl:SetPoint('LEFT', lootDropBtn, 'LEFT', 8, 0)
    lootDropLbl:SetPoint('RIGHT', lootDropBtn, 'RIGHT', -22, 0)
    lootDropLbl:SetJustifyH('LEFT')
    lootDropLbl:SetText(draft.loot)

    local lootMenu = buildFlatMenu(formPanel, lootDropBtn, 146, LOOT_PRESETS, function() return draft.loot end, function(preset)
        if draft.loot ~= preset then
            draft.loot = preset
            lootDropLbl:SetText(preset)
            markDirty()
        end
    end, 1, openMenus)
    lootDropBtn:SetScript('OnClick', function()
        local show = not lootMenu:IsShown()
        closeAllMenus(lootMenu)
        if show then lootMenu:Show() else lootMenu:Hide() end
    end)

    -- Row 3: Days + Time dropdowns (30-min intervals)
    local daysLbl = makeLabel(formPanel, 12, false, c.mutedText)
    daysLbl:SetPoint('TOPLEFT', formPanel, 'TOPLEFT', 12, -142)
    daysLbl:SetText(T('Дні рейдів'))
    local daySet = {}
    for _, d in ipairs(draft.days) do daySet[d] = true end
    for idx, d in ipairs(DAYS_ORDER) do
        local b = makeButton(formPanel, false)
        b:SetSize(33, 24)
        b:SetPoint('TOPLEFT', formPanel, 'TOPLEFT', 12 + (idx - 1) * 36, -160)
        stylePillButton(b, daySet[d] == true)
        b:SetText(T(d))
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

    local timeLbl = makeLabel(formPanel, 12, false, c.mutedText)
    timeLbl:SetPoint('TOPLEFT', formPanel, 'TOPLEFT', 274, -142)
    timeLbl:SetText(T('Час (від–до)'))

    local tStartBtn = makeSelectButton(formPanel, 68, 24)
    tStartBtn:SetPoint('TOPLEFT', formPanel, 'TOPLEFT', 274, -160)
    local tStartLbl = makeLabel(tStartBtn, 12, false, c.text)
    tStartLbl:SetPoint('LEFT', tStartBtn, 'LEFT', 6, 0)
    tStartLbl:SetPoint('RIGHT', tStartBtn, 'RIGHT', -18, 0)
    tStartLbl:SetJustifyH('CENTER')
    tStartLbl:SetText(draft.timeStart)

    local tStartMenu = buildFlatMenu(formPanel, tStartBtn, 188, TIME_OPTIONS, function() return draft.timeStart end, function(val)
        if draft.timeStart ~= val then
            draft.timeStart = val
            tStartLbl:SetText(val)
            markDirty()
        end
    end, 3, openMenus)
    tStartBtn:SetScript('OnClick', function()
        local show = not tStartMenu:IsShown()
        closeAllMenus(tStartMenu)
        if show then tStartMenu:Show() else tStartMenu:Hide() end
    end)

    local timeDash = makeLabel(formPanel, 12, false, c.mutedText)
    timeDash:SetPoint('LEFT', tStartBtn, 'RIGHT', 4, 0)
    timeDash:SetText('–')

    local tEndBtn = makeSelectButton(formPanel, 68, 24)
    tEndBtn:SetPoint('LEFT', timeDash, 'RIGHT', 4, 0)
    local tEndLbl = makeLabel(tEndBtn, 12, false, c.text)
    tEndLbl:SetPoint('LEFT', tEndBtn, 'LEFT', 6, 0)
    tEndLbl:SetPoint('RIGHT', tEndBtn, 'RIGHT', -18, 0)
    tEndLbl:SetJustifyH('CENTER')
    tEndLbl:SetText(draft.timeEnd)

    local tEndMenu = buildFlatMenu(formPanel, tEndBtn, 188, TIME_OPTIONS, function() return draft.timeEnd end, function(val)
        if draft.timeEnd ~= val then
            draft.timeEnd = val
            tEndLbl:SetText(val)
            markDirty()
        end
    end, 3, openMenus)
    tEndBtn:SetScript('OnClick', function()
        local show = not tEndMenu:IsShown()
        closeAllMenus(tEndMenu)
        if show then tEndMenu:Show() else tEndMenu:Hide() end
    end)

    -- Row 4: Needs (centered static count + - / + steppers, rectangular)
    needsLbl = makeLabel(formPanel, 12, false, c.mutedText)
    needsLbl:SetPoint('TOPLEFT', formPanel, 'TOPLEFT', 12, -192)
    updateNeedsLabel()
    local nx = 12
    for _, rKey in ipairs({ 'T', 'H', 'D' }) do
        local rBox = UIStyle.PanelFrame(formPanel, 'panelEdge')
        rBox:SetSize(132, 30)
        rBox:SetPoint('TOPLEFT', formPanel, 'TOPLEFT', nx, -210)

        local initCnt = tonumber(draft.needs[rKey]) or 0
        local rl = makeLabel(rBox, 12, true, initCnt > 0 and ROLE_COLORS[rKey] or c.mutedText)
        rl:SetPoint('LEFT', rBox, 'LEFT', 8, 0)
        rl:SetText(T(ROLE_LABELS[rKey]))

        local minusBtn = makeButton(rBox, nil)
        minusBtn:SetSize(20, 20)
        minusBtn:SetPoint('RIGHT', rBox, 'RIGHT', -56, 0)
        minusBtn:SetText('-')

        local cntLbl = makeLabel(rBox, 12, true, c.text)
        cntLbl:SetSize(28, 20)
        cntLbl:SetPoint('LEFT', minusBtn, 'RIGHT', 2, 0)
        cntLbl:SetJustifyH('CENTER')
        cntLbl:SetText(tostring(initCnt))

        local plusBtn = makeButton(rBox, nil)
        plusBtn:SetSize(20, 20)
        plusBtn:SetPoint('LEFT', cntLbl, 'RIGHT', 2, 0)
        plusBtn:SetText('+')

        local function syncRoleUI()
            local cur = tonumber(draft.needs[rKey]) or 0
            local col = cur > 0 and ROLE_COLORS[rKey] or c.mutedText
            rl:SetTextColor(col[1], col[2], col[3])
            cntLbl:SetText(tostring(cur))
        end
        roleSyncers[rKey] = syncRoleUI

        local function applyRoleVal(val)
            local otherSum = 0
            for _, k in ipairs({ 'T', 'H', 'D' }) do
                if k ~= rKey then otherSum = otherSum + (tonumber(draft.needs[k]) or 0) end
            end
            local maxForThis = math.max(0, maxNeedsBudget() - otherSum)
            local clamped = math.max(0, math.min(maxForThis, val))
            if clamped ~= (draft.needs[rKey] or 0) then
                draft.needs[rKey] = clamped
                syncRoleUI()
                markDirty()
            end
        end

        local function stepSize()
            return (type(IsShiftKeyDown) == 'function' and IsShiftKeyDown()) and 5 or 1
        end
        local function attachStepperTooltip(btn, signText)
            btn:SetScript('OnEnter', function(self)
                if not GameTooltip then return end
                GameTooltip:SetOwner(self, 'ANCHOR_TOP')
                GameTooltip:SetText(signText)
                GameTooltip:AddLine(T('Shift + клік — змінити на 5'), 0.75, 0.82, 0.9, true)
                GameTooltip:Show()
            if OldKraken.UIStyle and type(OldKraken.UIStyle.ApplyTooltipFont) == 'function' then OldKraken.UIStyle.ApplyTooltipFont(GameTooltip) end
            end)
            btn:SetScript('OnLeave', function()
                if GameTooltip then GameTooltip:Hide() end
            end)
        end

        minusBtn:SetScript('OnClick', function() applyRoleVal((draft.needs[rKey] or 0) - stepSize()) end)
        plusBtn:SetScript('OnClick', function() applyRoleVal((draft.needs[rKey] or 0) + stepSize()) end)
        attachStepperTooltip(minusBtn, T('Зменшити на 1'))
        attachStepperTooltip(plusBtn, T('Збільшити на 1'))
        nx = nx + 140
    end

    -- Description (180 B, multiline, explicit width for right-edge wrap)
    local descLbl = makeLabel(formPanel, 12, false, c.mutedText)
    descLbl:SetPoint('TOPLEFT', formPanel, 'TOPLEFT', 12, -248)
    descLbl:SetText(T('Опис (до 180 B)'))
    local descCounter = makeLabel(formPanel, 11, false, c.mutedText)
    descCounter:SetPoint('TOPRIGHT', formPanel, 'TOPRIGHT', -12, -248)

    local descPanel = makeRecessedBox(formPanel)
    descPanel:SetSize(leftW - 24, 72)
    descPanel:SetPoint('TOPLEFT', formPanel, 'TOPLEFT', 12, -266)

    local descBox = CreateFrame('EditBox', nil, descPanel)
    descBox:SetPoint('TOPLEFT', descPanel, 'TOPLEFT', 8, -6)
    descBox:SetPoint('BOTTOMRIGHT', descPanel, 'BOTTOMRIGHT', -8, 6)
    descBox:SetWidth(leftW - 40)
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
        if clean == draft.desc then
            descCounter:SetText(string.format('%d / 180 B', #clean))
            return
        end
        draft.desc = clean
        descCounter:SetText(string.format('%d / 180 B', #clean))
        markDirty()
    end)

    -- Open recruitment checkbox above subtle divider + single-row action footer
    local openBtn = CreateFrame('Button', nil, formPanel)
    openBtn:SetSize(160, 22)
    openBtn:SetPoint('TOPLEFT', formPanel, 'TOPLEFT', 12, -358)
    local openBox = UIStyle.PanelFrame(openBtn, 'panelEdge')
    openBox:SetSize(18, 18)
    openBox:SetPoint('LEFT', openBtn, 'LEFT', 0, 0)
    local openTick = openBox:CreateTexture(nil, 'OVERLAY')
    openTick:SetSize(16, 16)
    openTick:SetPoint('CENTER', openBox, 'CENTER', 0, 0)
    openTick:SetTexture('Interface\\Buttons\\UI-CheckBox-Check')
    if openTick.SetVertexColor then openTick:SetVertexColor(c.brandGold[1], c.brandGold[2], c.brandGold[3], 1) end
    local openLbl = makeLabel(openBtn, 12, false, c.text)
    openLbl:SetPoint('LEFT', openBox, 'RIGHT', 8, 0)
    openLbl:SetText(T('Набір відкрито'))
    local function refreshOpenCheck()
        if draft.open then openTick:Show() else openTick:Hide() end
        openLbl:SetTextColor((draft.open and c.text or c.mutedText)[1], (draft.open and c.text or c.mutedText)[2], (draft.open and c.text or c.mutedText)[3])
    end
    refreshOpenCheck()
    openBtn:SetScript('OnClick', function()
        draft.open = not draft.open
        refreshOpenCheck()
        markDirty()
    end)

    local footerSep = makeDivider(formPanel, leftW - 24, { c.brandGold[1], c.brandGold[2], c.brandGold[3], 0.28 })
    footerSep:SetPoint('BOTTOMLEFT', formPanel, 'BOTTOMLEFT', 12, 48)

    -- Single-row footer buttons: Delete + Announce + Save
    if editing then
        local delBtn = makeButton(formPanel, 'danger')
        delBtn:SetSize(86, 26)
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

        announceBtn = makeButton(formPanel, nil)
        announceBtn:SetSize(134, 26)
        announceBtn:SetPoint('LEFT', delBtn, 'RIGHT', 8, 0)

        updateAnnounceBtn = function()
            local rem = Statics:GetAnnounceCooldownRemaining(editing.id)
            local isOpen = draft.open and true or false
            if dirty then
                announceBtn:SetText(T('Анонс у гі-чат'))
                setBtnEnabled(announceBtn, false)
            elseif not isOpen then
                announceBtn:SetText(T('Анонс у гі-чат'))
                setBtnEnabled(announceBtn, false)
            elseif rem > 0 then
                local mm = math.floor(rem / 60)
                local ss = rem % 60
                announceBtn:SetText(string.format(T('Анонс (%d:%02d)'), mm, ss))
                setBtnEnabled(announceBtn, false)
            else
                announceBtn:SetText(T('Анонс у гі-чат'))
                setBtnEnabled(announceBtn, true)
            end
        end
        updateAnnounceBtn()
        announceBtn:SetScript('OnEnter', function(self)
            if not GameTooltip or not dirty then return end
            GameTooltip:SetOwner(self, 'ANCHOR_TOP')
            GameTooltip:SetText(T('Є незбережені зміни'))
            GameTooltip:AddLine(T('Спочатку збережіть зміни, щоб надіслати актуальний анонс у гі-чат.'), 0.75, 0.82, 0.9, true)
            GameTooltip:Show()
            if OldKraken.UIStyle and type(OldKraken.UIStyle.ApplyTooltipFont) == 'function' then OldKraken.UIStyle.ApplyTooltipFont(GameTooltip) end
        end)
        announceBtn:SetScript('OnLeave', function()
            if GameTooltip then GameTooltip:Hide() end
        end)
        announceBtn:SetScript('OnClick', function()
            if dirty then return end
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
    end

    saveBtn = makeButton(formPanel, 'primary')
    saveBtn:SetSize(editing and 176 or 196, 26)
    saveBtn:SetPoint('BOTTOMRIGHT', formPanel, 'BOTTOMRIGHT', -12, 12)
    saveBtn:SetText(editing and T('Зберегти зміни') or T('Створити й опублікувати'))
    saveBtn:SetScript('OnClick', function()
        local saved, err = Statics:SaveStatic(draft)
        if saved then
            selectedStaticId = nil
            currentView = 'browse'
            refreshUI()
        elseif err == 'too_large' or err == 'invalid_roster' then
            reportStaticError(err)
        elseif OldKraken.PrintError then
            OldKraken:PrintError(T('Перевірте поля статика: ') .. tostring(err))
        end
    end)
    updateSaveState()

    -- Right column: Live Preview + Inbox
    previewCardHolder = track(CreateFrame('Frame', nil, scrollChild))
    previewCardHolder:SetSize(CARD_W, CARD_H)
    previewCardHolder:SetPoint('TOPRIGHT', scrollChild, 'TOPRIGHT', 0, -26)
    local previewHdr = makeLabel(previewCardHolder, 12, true, c.brandGold)
    previewHdr:SetPoint('BOTTOMLEFT', previewCardHolder, 'TOPLEFT', 2, 4)
    previewHdr:SetText(T('Вигляд картки у вітрині'))
    if editing and editing.rl == me then
        local createEventBtn = track(makeButton(scrollChild, 'primary', { rounded = true, height = 22 }))
        createEventBtn:SetSize(168, 22)
        createEventBtn:SetPoint('BOTTOMRIGHT', previewCardHolder, 'TOPRIGHT', 0, 2)
        createEventBtn:SetText(T('Додати в календар'))
        local canCreateEvent = OldKraken.GuildEvents and type(OldKraken.GuildEvents.OpenCreateFromStatic) == 'function'
        setBtnEnabled(createEventBtn, canCreateEvent and true or false)
        createEventBtn:SetScript('OnEnter', function(self)
            if not GameTooltip then return end
            GameTooltip:SetOwner(self, 'ANCHOR_TOP')
            GameTooltip:SetText(T('Створити івент зі статика'))
            GameTooltip:AddLine(T('Відкриє форму події на найближчий день із розкладу з підтягнутими назвою, описом і ростером (основа → прийняті, резерв → резерв).'), 0.78, 0.84, 0.92, true)
            if dirty then
                GameTooltip:AddLine(T('Використовується остання збережена версія статика.'), 0.95, 0.78, 0.35, true)
            end
            GameTooltip:Show()
            if OldKraken.UIStyle and type(OldKraken.UIStyle.ApplyTooltipFont) == 'function' then OldKraken.UIStyle.ApplyTooltipFont(GameTooltip) end
        end)
        createEventBtn:SetScript('OnLeave', function()
            if GameTooltip then GameTooltip:Hide() end
        end)
        createEventBtn:SetScript('OnClick', function()
            if not OldKraken.GuildEvents or type(OldKraken.GuildEvents.OpenCreateFromStatic) ~= 'function' then return end
            local seed = Statics:BuildEventSeed(editing)
            if seed then
                OldKraken.GuildEvents:OpenCreateFromStatic(seed)
            end
        end)

        local rotationTopBtn = track(makeButton(scrollChild, nil, { rounded = true, height = 22 }))
        rotationTopBtn:SetSize(82, 22)
        rotationTopBtn:SetPoint('RIGHT', createEventBtn, 'LEFT', -6, 0)
        rotationTopBtn:SetText(T('Ротація'))
        rotationTopBtn:SetScript('OnClick', function()
            rotationSelected = nil
            rotationAddingPreset = false
            rotationPresetIdx = 1
            currentView = 'rotation'
            refreshUI()
        end)
    end
    refreshPreview()

    local rightY = -26 - CARD_H - 14
    local leftY = -466
    local rosterPanelH = 0
    local inboxPanelH = 0

    if editing then
        local inbox = Statics:GetInboxForStatic(editing.id) or {}
        local curCardY = -40
        local inboxCardsH = 0
        if #inbox > 0 then
            for idx, app in ipairs(inbox) do
                local hasNote = (app.note or '') ~= ''
                local isPending = (app.status == 'pending')
                local cardH = 48 + (hasNote and 28 or 0) + (isPending and 30 or 0)
                inboxCardsH = inboxCardsH + cardH + 8
            end
        end
        inboxPanelH = 44 + (#inbox == 0 and 40 or inboxCardsH)
        local inboxPanel = track(CreateFrame('Frame', nil, scrollChild))
        inboxPanel:SetSize(CARD_W, inboxPanelH)
        inboxPanel:SetPoint('TOPLEFT', scrollChild, 'TOPLEFT', CONTENT_W - CARD_W, rightY)
        UIStyle.Panel(inboxPanel, 0, 0, CARD_W, inboxPanelH)

        local inboxHdr = makeLabel(inboxPanel, 14, true, c.brandGold)
        inboxHdr:SetPoint('TOPLEFT', inboxPanel, 'TOPLEFT', 12, -10)
        inboxHdr:SetText(T('Черга заявок'))

        local inboxCnt = makeLabel(inboxPanel, 12, true, c.text)
        inboxCnt:SetPoint('TOPRIGHT', inboxPanel, 'TOPRIGHT', -12, -11)
        inboxCnt:SetText(tostring(#inbox))

        local inboxLine = makeDivider(inboxPanel, CARD_W - 24, { c.brandGold[1], c.brandGold[2], c.brandGold[3], 0.35 })
        inboxLine:SetPoint('TOPLEFT', inboxPanel, 'TOPLEFT', 12, -32)

        if #inbox == 0 then
            local noApps = makeLabel(inboxPanel, 12, false, c.mutedText)
            noApps:SetPoint('TOPLEFT', inboxPanel, 'TOPLEFT', 12, -44)
            noApps:SetText(T('Поки немає вхідних заявок.'))
        else
            for _, app in ipairs(inbox) do
                local noteText = app.note or ''
                local hasNote = noteText ~= ''
                local isPending = (app.status == 'pending')
                local cardH = 48 + (hasNote and 28 or 0) + (isPending and 30 or 0)
                local aCard = CreateFrame('Frame', nil, inboxPanel)
                local innerW = CARD_W - 24
                aCard:SetSize(innerW, cardH)
                aCard:SetPoint('TOPLEFT', inboxPanel, 'TOPLEFT', 12, curCardY)
                UIStyle.Panel(aCard, 0, 0, innerW, cardH)
                curCardY = curCardY - (cardH + 8)

                local levelPart = app.level and (' (' .. tostring(app.level) .. ')') or ''
                local roleColored = colorWrap(T(ROLE_LABELS[app.role] or 'DPS'), ROLE_COLORS[app.role] or c.text)
                local aName = makeLabel(aCard, 13, true, c.text)
                aName:SetPoint('TOPLEFT', aCard, 'TOPLEFT', 10, -8)
                aName:SetText(string.format('%s%s · %s', coloredName(app.applicant, app.classFile), levelPart, roleColored))

                local stColor = statusColor(app.status, c)
                local stBadge = UIStyle.PanelFrame(aCard, 'panelEdge')
                stBadge:SetSize(74, 20)
                stBadge:SetPoint('TOPRIGHT', aCard, 'TOPRIGHT', -10, -7)
                tintBorder(stBadge, stColor, 0.65)
                local stLbl = makeLabel(stBadge, 11, true, stColor)
                stLbl:SetPoint('CENTER')
                stLbl:SetText(T(STATUS_LABELS[app.status] or 'Очікує'))

                local armBtn = makeArmoryButton(aCard, app.applicant)
                armBtn:SetPoint('RIGHT', stBadge, 'LEFT', -6, 0)

                local info = makeLabel(aCard, 11, false, c.mutedText)
                info:SetPoint('TOPLEFT', aCard, 'TOPLEFT', 10, -28)
                local attText = T(ATTENDANCE_LABELS[app.attendance] or app.attendance or 'Стабільно всі дні')
                local appIlvl = tonumber(app.ilvl) and math.floor(app.ilvl) or nil
                if appIlvl and appIlvl > 0 then
                    attText = attText .. string.format(' · |cffe6edf7ilvl: %d|r', appIlvl)
                end
                info:SetText(attText)

                if hasNote then
                    local quoteBar = aCard:CreateTexture(nil, 'ARTWORK')
                    quoteBar:SetSize(2, 22)
                    quoteBar:SetPoint('TOPLEFT', aCard, 'TOPLEFT', 10, -46)
                    if quoteBar.SetColorTexture then
                        quoteBar:SetColorTexture(c.mutedText[1], c.mutedText[2], c.mutedText[3], 0.55)
                    end

                    local note = makeLabel(aCard, 11, false, c.text)
                    note:SetPoint('TOPLEFT', aCard, 'TOPLEFT', 18, -46)
                    note:SetPoint('RIGHT', aCard, 'RIGHT', -10, 0)
                    note:SetHeight(26)
                    note:SetJustifyH('LEFT')
                    note:SetJustifyV('TOP')
                    if note.SetWordWrap then note:SetWordWrap(true) end
                    note:SetText(noteText)
                end

                if app.status == 'pending' then
                    local accBtn = makeButton(aCard, 'primary')
                    accBtn:SetSize(92, 22)
                    accBtn:SetPoint('BOTTOMLEFT', aCard, 'BOTTOMLEFT', 10, 8)
                    accBtn:SetText(T('Прийняти'))
                    accBtn:SetScript('OnClick', function()
                        local ok, err = Statics:DecideApplication(app.id, 'accepted')
                        if not ok then reportStaticError(err) end
                        refreshUI()
                    end)

                    local rejBtn = makeButton(aCard, nil, { rounded = true })
                    rejBtn:SetSize(92, 22)
                    rejBtn:SetPoint('LEFT', accBtn, 'RIGHT', 8, 0)
                    rejBtn:SetText(T('Відхилити'))
                    local rejFs = rejBtn.GetFontString and rejBtn:GetFontString()
                    if rejFs then rejFs:SetTextColor(c.mutedText[1], c.mutedText[2], c.mutedText[3]) end
                    rejBtn:SetScript('OnEnter', function()
                        if rejFs then rejFs:SetTextColor(1, 0.48, 0.43) end
                    end)
                    rejBtn:SetScript('OnLeave', function()
                        if rejFs then rejFs:SetTextColor(c.mutedText[1], c.mutedText[2], c.mutedText[3]) end
                    end)
                    rejBtn:SetScript('OnClick', function()
                        Statics:DecideApplication(app.id, 'rejected')
                        refreshUI()
                    end)
                end
            end
        end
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
        inboxPanelH = 56
    end

    -- Roster section below form (left column, framed container + 2-column member cards)
    local rosterPanel = track(UIStyle.PanelFrame(scrollChild, 'panelEdge'))
    rosterPanel:SetPoint('TOPLEFT', scrollChild, 'TOPLEFT', 0, leftY)

    local rosterHdr = makeLabel(rosterPanel, 14, true, c.brandGold)
    rosterHdr:SetPoint('TOPLEFT', rosterPanel, 'TOPLEFT', 12, -10)
    rosterHdr:SetText(T('Склад статика'))

    local rosterCnt = makeLabel(rosterPanel, 12, true, c.text)
    rosterCnt:SetPoint('TOPRIGHT', rosterPanel, 'TOPRIGHT', -12, -11)
    rosterCntRef = rosterCnt

    local inviteAllBtn = nil
    if editing and editing.rl == me then
        inviteAllBtn = makeButton(rosterPanel, 'primary', { rounded = true, height = 22 })
        inviteAllBtn:SetSize(124, 22)
        inviteAllBtn:SetPoint('RIGHT', rosterCnt, 'LEFT', -10, 0)
        inviteAllBtn:SetText(T('Запросити всіх'))
        inviteAllBtn:SetScript('OnClick', function()
            if type(Statics.InviteAll) == 'function' then
                Statics:InviteAll(editing.id)
                refreshUI()
            end
        end)
    end

    local rosterLine = makeDivider(rosterPanel, leftW - 24, { c.brandGold[1], c.brandGold[2], c.brandGold[3], 0.35 })
    rosterLine:SetPoint('TOPLEFT', rosterPanel, 'TOPLEFT', 12, -32)

    local function updateScrollHeight()
        local leftEnd = math.abs(leftY) + rosterPanelH + 20
        local rightEnd = math.abs(rightY) + inboxPanelH + 20
        scrollChild:SetHeight(math.max(leftEnd, rightEnd, 510))
    end

    local rosterBodyItems = {}
    local function rebuildRosterCards()
        for _, item in ipairs(rosterBodyItems) do
            if item.Hide then item:Hide() end
            if item.SetParent then item:SetParent(nil) end
        end
        rosterBodyItems = {}

        local rowCount = #draft.roster
        rosterPanelH = 44 + (rowCount == 0 and 40 or (rowCount * 42 + 8))
        rosterPanel:SetSize(leftW, rosterPanelH)
        updateRosterHeader()
        if inviteAllBtn then
            local canInvite = type(Statics.HasInvitableMembers) == 'function'
                and Statics:HasInvitableMembers(editing.id)
            setBtnEnabled(inviteAllBtn, canInvite)
        end

        if #draft.roster == 0 then
            local noRoster = makeLabel(rosterPanel, 12, false, c.mutedText)
            noRoster:SetPoint('TOPLEFT', rosterPanel, 'TOPLEFT', 12, -44)
            noRoster:SetWidth(leftW - 24)
            noRoster:SetJustifyH('LEFT')
            noRoster:SetText(editing and T('Поки немає учасників у складі. Прийміть заявки праворуч.')
                or T('Поки немає учасників у складі.'))
            rosterBodyItems[#rosterBodyItems + 1] = noRoster
        else
            local rowW = leftW - 24
            for idx, m in ipairs(draft.roster) do
                local mCard = CreateFrame('Frame', nil, rosterPanel)
                mCard:SetSize(rowW, 36)
                mCard:SetPoint('TOPLEFT', rosterPanel, 'TOPLEFT', 12, -40 - (idx - 1) * 42)
                local rowBg = mCard:CreateTexture(nil, 'BACKGROUND')
                rowBg:SetAllPoints(mCard)
                local alphaBg = (idx % 2 == 1) and 0.90 or 0.55
                if rowBg.SetColorTexture then
                    rowBg:SetColorTexture(0.025, 0.032, 0.048, alphaBg)
                else
                    rowBg:SetTexture(0.025, 0.032, 0.048, alphaBg)
                end
                rosterBodyItems[#rosterBodyItems + 1] = mCard

                local xBtn = makeButton(mCard, nil, { rounded = true })
                xBtn:SetSize(22, 22)
                xBtn:SetPoint('RIGHT', mCard, 'RIGHT', -6, 0)
                xBtn:SetText('×')
                local xFs = xBtn.GetFontString and xBtn:GetFontString()
                if xFs then
                    if xFs.ClearAllPoints then xFs:ClearAllPoints(); xFs:SetPoint('CENTER', xBtn, 'CENTER', 0, 0) end
                    xFs:SetTextColor(c.mutedText[1], c.mutedText[2], c.mutedText[3])
                end
                xBtn:SetScript('OnEnter', function(self)
                    if xFs then xFs:SetTextColor(1, 0.48, 0.43) end
                    if GameTooltip then
                        GameTooltip:SetOwner(self, 'ANCHOR_TOP')
                        GameTooltip:SetText(T('Виключити зі складу статика'))
                        GameTooltip:Show()
            if OldKraken.UIStyle and type(OldKraken.UIStyle.ApplyTooltipFont) == 'function' then OldKraken.UIStyle.ApplyTooltipFont(GameTooltip) end
                    end
                end)
                xBtn:SetScript('OnLeave', function()
                    if xFs then xFs:SetTextColor(c.mutedText[1], c.mutedText[2], c.mutedText[3]) end
                    if GameTooltip then GameTooltip:Hide() end
                end)
                xBtn:SetScript('OnClick', function()
                    if editing then
                        local ok, err = Statics:RemoveRosterMember(editing.id, m.name)
                        if not ok then reportStaticError(err) end
                        refreshUI()
                    else
                        local wasReserve = m.reserve == true
                        local removedRole = m.role
                        table.remove(draft.roster, idx)
                        if not wasReserve and removedRole and draft.needs[removedRole] ~= nil then
                            local otherSum = 0
                            for _, k in ipairs({ 'T', 'H', 'D' }) do
                                if k ~= removedRole then otherSum = otherSum + (tonumber(draft.needs[k]) or 0) end
                            end
                            local maxForThis = math.max(0, maxNeedsBudget() - otherSum)
                            draft.needs[removedRole] = math.min(maxForThis, (tonumber(draft.needs[removedRole]) or 0) + 1)
                            if roleSyncers[removedRole] then roleSyncers[removedRole]() end
                        end
                        updateNeedsLabel()
                        rebuildRosterCards()
                        refreshPreview()
                    end
                end)

                local armBtn = makeArmoryButton(mCard, m.name)
                armBtn:SetPoint('RIGHT', xBtn, 'LEFT', -4, 0)

                local resBtn = makeButton(mCard, m.reserve == true and 'primary' or nil, { rounded = true })
                resBtn:SetSize(22, 22)
                resBtn:SetPoint('RIGHT', armBtn, 'LEFT', -4, 0)
                resBtn:SetText(T('Р'))
                local resFs = resBtn.GetFontString and resBtn:GetFontString()
                if resFs then
                    if UIStyle.Font then UIStyle.Font(resFs, 12, true) end
                    if resFs.ClearAllPoints then resFs:ClearAllPoints(); resFs:SetPoint('CENTER', resBtn, 'CENTER', 1, 0) end
                end
                local mainCount = getRosterCounts(draft)
                local mainFull = m.reserve == true and mainCount >= (tonumber(draft.size) or 20)
                resBtn:SetScript('OnEnter', function(self)
                    if GameTooltip then
                        GameTooltip:SetOwner(self, 'ANCHOR_TOP')
                        GameTooltip:SetText(m.reserve == true and T('Повернути в основу') or T('Перевести в резерв'))
                        if mainFull then
                            GameTooltip:AddLine(T('Основний склад статика вже заповнений — спочатку переведіть когось у резерв або звільніть місце.'), 1, 0.48, 0.43, true)
                        end
                        GameTooltip:Show()
            if OldKraken.UIStyle and type(OldKraken.UIStyle.ApplyTooltipFont) == 'function' then OldKraken.UIStyle.ApplyTooltipFont(GameTooltip) end
                    end
                end)
                resBtn:SetScript('OnLeave', function()
                    if GameTooltip then GameTooltip:Hide() end
                end)
                if mainFull and resBtn.SetAlpha then
                    resBtn:SetAlpha(0.45)
                end
                resBtn:SetScript('OnClick', function()
                    if editing then
                        local ok, err = Statics:SetRosterMemberReserve(editing.id, m.name, m.reserve ~= true)
                        if ok then
                            refreshUI()
                        else
                            reportStaticError(err)
                        end
                    else
                        if m.reserve == true then
                            local currentMain = getRosterCounts(draft)
                            if currentMain >= (tonumber(draft.size) or 20) then
                                reportStaticError('main_full')
                                return
                            end
                            m.reserve = nil
                            if m.role and draft.needs[m.role] ~= nil then
                                draft.needs[m.role] = math.max(0, (tonumber(draft.needs[m.role]) or 0) - 1)
                                if roleSyncers[m.role] then roleSyncers[m.role]() end
                            end
                        else
                            m.reserve = true
                            if m.role and draft.needs[m.role] ~= nil then
                                local otherSum = 0
                                for _, k in ipairs({ 'T', 'H', 'D' }) do
                                    if k ~= m.role then otherSum = otherSum + (tonumber(draft.needs[k]) or 0) end
                                end
                                local maxForThis = math.max(0, maxNeedsBudget() - otherSum)
                                draft.needs[m.role] = math.min(maxForThis, (tonumber(draft.needs[m.role]) or 0) + 1)
                                if roleSyncers[m.role] then roleSyncers[m.role]() end
                            end
                        end
                        updateNeedsLabel()
                        rebuildRosterCards()
                        refreshPreview()
                    end
                end)

                local rightAnchor = resBtn
                if m.name ~= me then
                    local wBtn = makeButton(mCard, nil, { rounded = true })
                    wBtn:SetSize(22, 22)
                    wBtn:SetPoint('RIGHT', resBtn, 'LEFT', -4, 0)
                    wBtn:SetText(T('Ш'))
                    local wFs = wBtn.GetFontString and wBtn:GetFontString()
                    if wFs then
                        if UIStyle.Font then UIStyle.Font(wFs, 12, true) end
                        if wFs.ClearAllPoints then wFs:ClearAllPoints(); wFs:SetPoint('CENTER', wBtn, 'CENTER', 0, 0) end
                    end
                    local isMemOnline = Statics:IsPlayerOnline(m.name)
                    setBtnEnabled(wBtn, isMemOnline)
                    wBtn:SetScript('OnEnter', function(self)
                        if GameTooltip then
                            GameTooltip:SetOwner(self, 'ANCHOR_TOP')
                            GameTooltip:SetText(isMemOnline and T('Шепнути') or T('Гравець офлайн'))
                            GameTooltip:Show()
            if OldKraken.UIStyle and type(OldKraken.UIStyle.ApplyTooltipFont) == 'function' then OldKraken.UIStyle.ApplyTooltipFont(GameTooltip) end
                        end
                    end)
                    wBtn:SetScript('OnLeave', function()
                        if GameTooltip then GameTooltip:Hide() end
                    end)
                    wBtn:SetScript('OnClick', function()
                        openWhisperTo(m.name)
                    end)
                    rightAnchor = wBtn
                end

                local dot = attachOnlineDot(mCard, m.name, 10)
                local roleColored = colorWrap(T(ROLE_LABELS[m.role] or 'DPS'), ROLE_COLORS[m.role] or c.text)
                local resTag = m.reserve == true and (' · ' .. colorWrap(T('Резерв'), c.brandGold)) or ''
                local lineText = string.format('%s · %s%s', coloredName(m.name, m.classFile), roleColored, resTag)
                local selfAllowedRoles = nil
                if m.name == me then
                    if type(Statics.GetAllowedRolesForClass) == 'function' then
                        selfAllowedRoles = Statics:GetAllowedRolesForClass(m.classFile)
                    else
                        selfAllowedRoles = { 'T', 'H', 'D' }
                    end
                end
                if m.name == me and selfAllowedRoles and #selfAllowedRoles > 1 then
                    local roleBtn = CreateFrame('Button', nil, mCard)
                    roleBtn:SetPoint('TOPLEFT', dot, 'RIGHT', 6, 10)
                    roleBtn:SetPoint('BOTTOMRIGHT', rightAnchor, 'BOTTOMLEFT', -6, 4)
                    roleBtn:SetText(T(ROLE_LABELS[m.role] or 'DPS'))
                    local mLbl = makeLabel(roleBtn, 12, true, c.text)
                    mLbl:SetAllPoints(roleBtn)
                    mLbl:SetJustifyH('LEFT')
                    mLbl:SetText(lineText)
                    local roleNames = {}
                    for i = 1, #selfAllowedRoles do
                        roleNames[i] = T(ROLE_LABELS[selfAllowedRoles[i]] or selfAllowedRoles[i])
                    end
                    local roleHint = table.concat(roleNames, ' → ')
                    roleBtn:SetScript('OnEnter', function(self)
                        if not GameTooltip then return end
                        GameTooltip:SetOwner(self, 'ANCHOR_TOP')
                        GameTooltip:SetText(T('Змінити роль'))
                        GameTooltip:AddLine(string.format('%s: %s', T('Натисніть, щоб перемкнути роль'), roleHint), 0.75, 0.82, 0.9, true)
                        GameTooltip:Show()
                        if OldKraken.UIStyle and type(OldKraken.UIStyle.ApplyTooltipFont) == 'function' then OldKraken.UIStyle.ApplyTooltipFont(GameTooltip) end
                    end)
                    roleBtn:SetScript('OnLeave', function()
                        if GameTooltip then GameTooltip:Hide() end
                    end)
                    roleBtn:SetScript('OnClick', function()
                        local oldRole = m.role or 'D'
                        local nextIdx = 1
                        for i = 1, #selfAllowedRoles do
                            if selfAllowedRoles[i] == oldRole then
                                nextIdx = (i % #selfAllowedRoles) + 1
                                break
                            end
                        end
                        local newRole = selfAllowedRoles[nextIdx] or 'D'
                        if newRole == oldRole then return end
                        m.role = newRole
                        if m.reserve ~= true then
                            if draft.needs[oldRole] ~= nil then
                                draft.needs[oldRole] = (tonumber(draft.needs[oldRole]) or 0) + 1
                            end
                            if draft.needs[newRole] ~= nil then
                                draft.needs[newRole] = math.max(0, (tonumber(draft.needs[newRole]) or 0) - 1)
                            end
                            clampNeedsToSize()
                        end
                        markDirty()
                        rebuildRosterCards()
                    end)
                else
                    local mLbl = makeLabel(mCard, 12, true, c.text)
                    mLbl:SetPoint('LEFT', dot, 'RIGHT', 6, 0)
                    mLbl:SetPoint('RIGHT', rightAnchor, 'LEFT', -6, 0)
                    mLbl:SetJustifyH('LEFT')
                    mLbl:SetText(lineText)
                end
            end
        end

        updateScrollHeight()
    end

    rebuildRosterCards()
end

local function renderDetails()
    local c = UIStyle.Colors
    local s = selectedStaticId and Statics:GetStatic(selectedStaticId) or nil
    if not s then
        currentView = 'browse'
        renderBrowse()
        return
    end

    -- Left column: Info + Roster (top-aligned with right form)
    local leftCard, leftCardH = createStaticCard(scrollChild, s, 0, -8, function() end, true, { compact = true })
    track(leftCard)
    local leftY = -8 - (leftCardH or CARD_H) - 14
    local mainCount, reserveCount, totalCount = getRosterCounts(s)
    local filled = mainCount
    local rosterHdr = track(makeLabel(scrollChild, 14, true, c.brandGold))
    rosterHdr:SetPoint('TOPLEFT', scrollChild, 'TOPLEFT', 0, leftY)
    rosterHdr:SetText(reserveCount > 0 and string.format(T('Склад (%d/%d · резерв: %d)'), mainCount, s.size, reserveCount) or string.format(T('Склад (%d/%d)'), mainCount, s.size))
    leftY = leftY - 24

    if totalCount == 0 then
        local emptyRoster = track(CreateFrame('Frame', nil, scrollChild))
        emptyRoster:SetSize(CARD_W, 56)
        emptyRoster:SetPoint('TOPLEFT', scrollChild, 'TOPLEFT', 0, leftY)
        UIStyle.Panel(emptyRoster, 0, 0, CARD_W, 56)

        local noRoster = makeLabel(emptyRoster, 12, false, c.mutedText)
        noRoster:SetPoint('LEFT', emptyRoster, 'LEFT', 12, 0)
        noRoster:SetText(T('У складі поки немає учасників.'))
        leftY = leftY - 66
    else
        for _, m in ipairs(s.roster or {}) do
            local row = track(CreateFrame('Frame', nil, scrollChild))
            row:SetSize(CARD_W, 32)
            row:SetPoint('TOPLEFT', scrollChild, 'TOPLEFT', 0, leftY)
            UIStyle.Panel(row, 0, 0, CARD_W, 32)

            local dot = attachOnlineDot(row, m.name, 10)
            local lbl = makeLabel(row, 12, true, c.text)
            lbl:SetPoint('LEFT', dot, 'RIGHT', 6, 0)
            local resSuffix = m.reserve == true and (' · ' .. colorWrap(T('Резерв'), c.brandGold)) or ''
            lbl:SetText(string.format('%s · %s%s', coloredName(m.name, m.classFile), T(ROLE_LABELS[m.role] or 'DPS'), resSuffix))

            local armBtn = makeArmoryButton(row, m.name)
            armBtn:SetPoint('RIGHT', row, 'RIGHT', -8, 0)
            leftY = leftY - 38
        end
    end

    -- Right column: Application Form
    local formPanel = track(CreateFrame('Frame', nil, scrollChild))
    formPanel:SetSize(CARD_W, 382)
    formPanel:SetPoint('TOPRIGHT', scrollChild, 'TOPRIGHT', 0, -8)
    UIStyle.Panel(formPanel, 0, 0, CARD_W, 382)

    local backBtn = makeBackButton(formPanel, function()
        currentView = 'browse'
        refreshUI()
    end)

    local fHdr = makeLabel(formPanel, 15, true, c.brandGold)
    fHdr:SetPoint('TOPLEFT', formPanel, 'TOPLEFT', 12, -10)
    fHdr:SetPoint('RIGHT', backBtn, 'LEFT', -8, 0)
    fHdr:SetJustifyH('LEFT')
    fHdr:SetText(T('Подача заявки'))

    local fHdrLine = makeDivider(formPanel, CARD_W - 24, { c.brandGold[1], c.brandGold[2], c.brandGold[3], 0.45 })
    fHdrLine:SetPoint('TOPLEFT', formPanel, 'TOPLEFT', 12, -32)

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
    if OldKraken.GroupFinder and type(OldKraken.GroupFinder.PreferredRole) == 'function' then
        local pref = OldKraken.GroupFinder:PreferredRole()
        if pref == 'tank' then
            selectedRole = 'T'
        elseif pref == 'healer' then
            selectedRole = 'H'
        end
    end
    local selectedAtt = 'full'
    local noteText = ''

    local charLbl = makeLabel(formPanel, 12, false, c.mutedText)
    charLbl:SetPoint('TOPLEFT', formPanel, 'TOPLEFT', 12, -40)
    charLbl:SetText(T('Персонаж (Мейн / Твінк)'))

    local submitBtn
    local withdrawBtn
    local formLocked = false
    local updateSubmitState

    local function charDisplay(ch)
        return string.format('%s (%d %s · %s)', ch.name, tonumber(ch.level) or 60, ch.classFile or '', ch.isMain and T('Мейн') or T('Альт'))
    end

    local charDropBtn = makeSelectButton(formPanel, CARD_W - 24, 26)
    charDropBtn:SetPoint('TOPLEFT', formPanel, 'TOPLEFT', 12, -58)
    local charDropLbl = makeLabel(charDropBtn, 12, false, c.text)
    charDropLbl:SetPoint('LEFT', charDropBtn, 'LEFT', 8, 0)
    charDropLbl:SetPoint('RIGHT', charDropBtn, 'RIGHT', -22, 0)
    charDropLbl:SetJustifyH('LEFT')
    charDropLbl:SetText(charDisplay(selectedChar))

    local detailsMenus = {}
    local function closeDetailsMenus(except)
        for _, m in ipairs(detailsMenus) do
            if m ~= except and m.IsShown and m:IsShown() then m:Hide() end
        end
    end

    local charItems = {}
    for _, ch in ipairs(chars) do
        charItems[#charItems + 1] = { value = ch.name, label = charDisplay(ch), char = ch }
    end
    local charMenu = buildFlatMenu(formPanel, charDropBtn, CARD_W - 24, charItems, function() return selectedChar.name end, function(_, item)
        selectedChar = item.char
        charDropLbl:SetText(charDisplay(selectedChar))
        updateSubmitState()
    end, 1, detailsMenus)
    charDropBtn:SetScript('OnClick', function()
        local show = not charMenu:IsShown()
        closeDetailsMenus(charMenu)
        if show then charMenu:Show() else charMenu:Hide() end
    end)

    -- Role selection cards (Танк / Лікар / DPS with "Вільно: N")
    local roleLbl = makeLabel(formPanel, 12, false, c.mutedText)
    roleLbl:SetPoint('TOPLEFT', formPanel, 'TOPLEFT', 12, -94)
    roleLbl:SetText(T('Оберіть роль'))

    local roleCards = {}
    local function syncRoleCards()
        for rKey, card in pairs(roleCards) do
            local active = (selectedRole == rKey)
            if type(card.fill) == 'table' and type(card.fill.SetColorTexture) == 'function' then
                if active then
                    card.fill:SetColorTexture(c.primaryButton[1], c.primaryButton[2], c.primaryButton[3], 0.28)
                else
                    card.fill:SetColorTexture(c.panel[1], c.panel[2], c.panel[3], c.panel[4] or 0.95)
                end
            end
            tintBorder(card, active and c.primaryButton or c.panelEdge, active and 0.95 or 0.65)
        end
    end

    local needs = s.needs or { T = 0, H = 0, D = 0 }
    for idx, rKey in ipairs({ 'T', 'H', 'D' }) do
        local rCard = CreateFrame('Button', nil, formPanel)
        rCard:SetSize(129, 44)
        rCard:SetPoint('TOPLEFT', formPanel, 'TOPLEFT', 12 + (idx - 1) * 137, -112)
        local bg = UIStyle.PanelFrame(rCard, 'panelEdge')
        bg:SetAllPoints(rCard)
        if bg.EnableMouse then bg:EnableMouse(false) end
        rCard.fill = bg.fill
        rCard.borderEdges = bg.borderEdges

        local rTitle = makeLabel(bg, 12, true, ROLE_COLORS[rKey] or c.text)
        rTitle:SetPoint('TOPLEFT', bg, 'TOPLEFT', 10, -7)
        rTitle:SetText(T(ROLE_LABELS[rKey]))

        local rFree = makeLabel(bg, 11, false, c.mutedText)
        rFree:SetPoint('TOPLEFT', bg, 'TOPLEFT', 10, -24)
        rFree:SetText(string.format(T('Вільно: %d'), tonumber(needs[rKey]) or 0))

        roleCards[rKey] = rCard
        rCard:SetScript('OnClick', function()
            if formLocked then return end
            selectedRole = rKey
            syncRoleCards()
        end)
    end
    syncRoleCards()

    -- Attendance dropdown
    local attLbl = makeLabel(formPanel, 12, false, c.mutedText)
    attLbl:SetPoint('TOPLEFT', formPanel, 'TOPLEFT', 12, -166)
    attLbl:SetText(T('Відвідуваність'))
    local dayCount = #(s.days or {})
    local attOpts = { { value = 'full', label = T('Стабільно всі дні') } }
    if dayCount == 2 then
        attOpts[#attOpts + 1] = { value = 'partial', label = T('Частково (1 з 2 днів)') }
    elseif dayCount >= 3 then
        attOpts[#attOpts + 1] = { value = 'partial', label = string.format(T('Частково (не всі з %d днів)'), dayCount) }
    end
    attOpts[#attOpts + 1] = { value = 'reserve', label = T('Резерв / заміна') }

    local attDropBtn = makeSelectButton(formPanel, CARD_W - 24, 26)
    attDropBtn:SetPoint('TOPLEFT', formPanel, 'TOPLEFT', 12, -184)
    local attDropLbl = makeLabel(attDropBtn, 12, false, c.text)
    attDropLbl:SetPoint('LEFT', attDropBtn, 'LEFT', 8, 0)
    attDropLbl:SetPoint('RIGHT', attDropBtn, 'RIGHT', -22, 0)
    attDropLbl:SetJustifyH('LEFT')
    attDropLbl:SetText(attOpts[1].label)

    local attMenu = buildFlatMenu(formPanel, attDropBtn, CARD_W - 24, attOpts, function() return selectedAtt end, function(val, item)
        selectedAtt = val
        attDropLbl:SetText(item.label)
    end, 1, detailsMenus)
    attDropBtn:SetScript('OnClick', function()
        if formLocked then return end
        local show = not attMenu:IsShown()
        closeDetailsMenus(attMenu)
        if show then attMenu:Show() else attMenu:Hide() end
    end)

    -- Note (150 B) + footer divider
    local noteY = -220
    local noteLbl = makeLabel(formPanel, 12, false, c.mutedText)
    noteLbl:SetPoint('TOPLEFT', formPanel, 'TOPLEFT', 12, noteY)
    noteLbl:SetText(T('Коментар РЛу (до 150 B)'))
    local noteCounter = makeLabel(formPanel, 11, false, c.mutedText)
    noteCounter:SetPoint('TOPRIGHT', formPanel, 'TOPRIGHT', -12, noteY)
    noteCounter:SetText('0 / 150 B')

    local notePanel = CreateFrame('Frame', nil, formPanel)
    notePanel:SetSize(CARD_W - 24, 58)
    notePanel:SetPoint('TOPLEFT', formPanel, 'TOPLEFT', 12, noteY - 18)
    local noteBg = notePanel:CreateTexture(nil, 'BACKGROUND')
    noteBg:SetAllPoints(notePanel)
    noteBg:SetColorTexture(0.018, 0.024, 0.038, 0.96)
    local nbCol = {0.22, 0.27, 0.36, 0.72}
    local nbTop = notePanel:CreateTexture(nil, 'BORDER')
    nbTop:SetPoint('TOPLEFT', notePanel, 'TOPLEFT', 0, 0)
    nbTop:SetPoint('TOPRIGHT', notePanel, 'TOPRIGHT', 0, 0)
    nbTop:SetHeight(1)
    nbTop:SetColorTexture(nbCol[1], nbCol[2], nbCol[3], nbCol[4])
    local nbBot = notePanel:CreateTexture(nil, 'BORDER')
    nbBot:SetPoint('BOTTOMLEFT', notePanel, 'BOTTOMLEFT', 0, 0)
    nbBot:SetPoint('BOTTOMRIGHT', notePanel, 'BOTTOMRIGHT', 0, 0)
    nbBot:SetHeight(1)
    nbBot:SetColorTexture(nbCol[1], nbCol[2], nbCol[3], nbCol[4])
    local nbLeft = notePanel:CreateTexture(nil, 'BORDER')
    nbLeft:SetPoint('TOPLEFT', notePanel, 'TOPLEFT', 0, -1)
    nbLeft:SetPoint('BOTTOMLEFT', notePanel, 'BOTTOMLEFT', 0, 1)
    nbLeft:SetWidth(1)
    nbLeft:SetColorTexture(nbCol[1], nbCol[2], nbCol[3], nbCol[4])
    local nbRight = notePanel:CreateTexture(nil, 'BORDER')
    nbRight:SetPoint('TOPRIGHT', notePanel, 'TOPRIGHT', 0, -1)
    nbRight:SetPoint('BOTTOMRIGHT', notePanel, 'BOTTOMRIGHT', 0, 1)
    nbRight:SetWidth(1)
    nbRight:SetColorTexture(nbCol[1], nbCol[2], nbCol[3], nbCol[4])

    local noteBox = CreateFrame('EditBox', nil, notePanel)
    noteBox:SetPoint('TOPLEFT', notePanel, 'TOPLEFT', 8, -6)
    noteBox:SetPoint('BOTTOMRIGHT', notePanel, 'BOTTOMRIGHT', -8, 6)
    noteBox:SetWidth(CARD_W - 40)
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

    local detailsFooterSep = makeDivider(formPanel, CARD_W - 24, { c.brandGold[1], c.brandGold[2], c.brandGold[3], 0.28 })
    detailsFooterSep:SetPoint('BOTTOMLEFT', formPanel, 'BOTTOMLEFT', 12, 48)

    local statusHint = makeLabel(formPanel, 11, false, c.brandGold)
    statusHint:SetPoint('BOTTOMLEFT', formPanel, 'BOTTOMLEFT', 12, 54)
    statusHint:SetWidth(CARD_W - 24)
    statusHint:SetJustifyH('LEFT')
    statusHint:Hide()
    notePanel:SetPoint('BOTTOMRIGHT', statusHint, 'TOPRIGHT', 0, 8)

    submitBtn = makeButton(formPanel, 'primary')
    submitBtn:SetSize(210, 26)
    submitBtn:SetPoint('BOTTOMRIGHT', formPanel, 'BOTTOMRIGHT', -12, 12)

    withdrawBtn = makeButton(formPanel, 'danger')
    withdrawBtn:SetSize(210, 26)
    withdrawBtn:SetPoint('BOTTOMRIGHT', formPanel, 'BOTTOMRIGHT', -12, 12)
    withdrawBtn:SetText(T('Відкликати заявку'))
    withdrawBtn:Hide()
    withdrawBtn:SetScript('OnClick', function()
        if Statics:WithdrawMyApplication(s.id, selectedChar.name) then
            refreshUI()
        end
    end)

    local function setFormReadOnly(locked)
        formLocked = locked and true or false
        local alpha = formLocked and 0.65 or 1
        for _, rCard in pairs(roleCards) do
            if rCard.SetAlpha then rCard:SetAlpha(alpha) end
        end
        setBtnEnabled(attDropBtn, not formLocked)
        if formLocked and attMenu.Hide then attMenu:Hide() end
        if notePanel.SetAlpha then notePanel:SetAlpha(alpha) end
        if noteBox.EnableMouse then noteBox:EnableMouse(not formLocked) end
        if formLocked and noteBox.ClearFocus then noteBox:ClearFocus() end
    end

    updateSubmitState = function()
        if not submitBtn then return end
        local inRoster = Statics:IsInRoster(s.id, selectedChar.name)
        local existingApp = Statics:GetMyAppFor(s.id, selectedChar.name)
        local isPending = existingApp and existingApp.status == 'pending'

        if isPending then
            selectedRole = existingApp.role or selectedRole
            syncRoleCards()
            selectedAtt = existingApp.attendance or selectedAtt
            for _, opt in ipairs(attOpts) do
                if opt.value == selectedAtt then
                    attDropLbl:SetText(opt.label)
                    break
                end
            end
            noteText = existingApp.note or ''
            noteBox:SetText(noteText)
            noteCounter:SetText(string.format('%d / 150 B', #noteText))
            setFormReadOnly(true)
            statusHint:SetText(existingApp.delivery == 'waiting' and T('Заявку збережено · зайдіть цим персонажем, коли РЛ онлайн') or T('Заявку надіслано · очікує розгляду РЛа'))
            statusHint:Show()
            submitBtn:Hide()
            withdrawBtn:Show()
            return
        end

        withdrawBtn:Hide()
        submitBtn:Show()
        setFormReadOnly(not s.open or inRoster)

        if s.open and filled >= s.size then
            statusHint:SetText(string.format(T('Основний склад заповнено (%d/%d) — заявка піде в резерв / на заміну'), filled, s.size))
            statusHint:Show()
        else
            statusHint:Hide()
        end

        if not s.open then
            submitBtn:SetText(T('Набір закрито'))
            setBtnEnabled(submitBtn, false)
        elseif inRoster then
            submitBtn:SetText(T('Ви вже в складі'))
            setBtnEnabled(submitBtn, false)
        elseif filled >= s.size then
            submitBtn:SetText(T('Подати заявку в резерв'))
            setBtnEnabled(submitBtn, true)
        else
            submitBtn:SetText(T('Подати заявку'))
            setBtnEnabled(submitBtn, true)
        end
    end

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
        local wBtn = makeButton(formPanel, nil)
        wBtn:SetSize(184, 26)
        wBtn:SetPoint('BOTTOMLEFT', formPanel, 'BOTTOMLEFT', 12, 12)
        local rlOnline = Statics:IsPlayerOnline(s.rl)
        wBtn:SetText(rlOnline and T('Шепнути РЛу') or T('Шепнути РЛу (офлайн)'))
        setBtnEnabled(wBtn, rlOnline)
        wBtn:SetScript('OnClick', function()
            openWhisperTo(s.rl, string.format('%s «%s»...', T('Привіт! Хочу приєднатись до статика'), s.name))
        end)
    end

    scrollChild:SetHeight(math.max(math.abs(leftY) + 20, 480))
end

local function getMyOwnedStatics()
    local me = Statics:GetPlayerIdentity()
    local out = {}
    if not me then return out end
    for _, s in ipairs(Statics:ListStatics()) do
        if s.rl == me and not s.relayed then
            out[#out + 1] = s
        end
    end
    return out
end

local function getHubScale()
    local hub = OldKraken and OldKraken.UIHub
    local f = hub and hub.frame
    local s = f and type(f.GetScale) == 'function' and tonumber((f:GetScale()))
    if s and s >= 0.75 and s <= 1.5 then return s end
    local dbScale = OldKraken.DB and OldKraken.DB.settings and tonumber(OldKraken.DB.settings.uiScale)
    if dbScale and dbScale >= 0.75 and dbScale <= 1.5 then return dbScale end
    return 1
end

local function registerSpecialFrame(name)
    if type(UISpecialFrames) ~= 'table' or type(name) ~= 'string' or name == '' then return end
    for i = 1, #UISpecialFrames do
        if UISpecialFrames[i] == name then return end
    end
    table.insert(UISpecialFrames, name)
end

local function openInviteModal(fa, ownStatics)
    if not fa or not ownStatics or #ownStatics == 0 then return end
    if inviteModal then
        inviteModal:Hide()
        inviteModal = nil
    end
    local c = UIStyle.Colors
    local dlg = CreateFrame('Frame', 'OldKrakenStaticsFaInviteDialog', UIParent)
    dlg:SetSize(380, 266)
    dlg:SetPoint('CENTER')
    dlg:EnableMouse(true)
    dlg:SetMovable(true)
    dlg:SetClampedToScreen(true)
    dlg:RegisterForDrag('LeftButton')
    dlg:SetScript('OnDragStart', dlg.StartMoving)
    dlg:SetScript('OnDragStop', dlg.StopMovingOrSizing)
    UIStyle.Window(dlg)
    dlg:SetFrameStrata('FULLSCREEN_DIALOG')
    dlg:SetFrameLevel(100)
    if dlg.SetScale then dlg:SetScale(getHubScale()) end
    registerSpecialFrame('OldKrakenStaticsFaInviteDialog')
    inviteModal = dlg

    local selectedIdx = 1
    local selectedRole = (fa.roles and fa.roles[1]) or 'D'
    local reserveMode = false

    local title = makeLabel(dlg, 14, true, c.brandGold)
    title:SetPoint('TOPLEFT', dlg, 'TOPLEFT', 14, -8)
    title:SetText(string.format(T('Запросити: %s'), fa.name))

    local closeBtn = makeButton(dlg, nil, { rounded = true })
    closeBtn:SetSize(22, 22)
    closeBtn:SetPoint('TOPRIGHT', dlg, 'TOPRIGHT', -8, -4)
    closeBtn:SetText('×')
    closeBtn:SetScript('OnClick', function() dlg:Hide() end)

    local stLbl = makeLabel(dlg, 12, false, c.mutedText)
    stLbl:SetPoint('TOPLEFT', dlg, 'TOPLEFT', 14, -44)
    stLbl:SetText(T('Статик:'))

    local stBtn = makeButton(dlg, nil, { rounded = true })
    stBtn:SetSize(352, 26)
    stBtn:SetPoint('TOPLEFT', dlg, 'TOPLEFT', 14, -62)

    local roleLbl = makeLabel(dlg, 12, false, c.mutedText)
    roleLbl:SetPoint('TOPLEFT', dlg, 'TOPLEFT', 14, -96)
    roleLbl:SetText(T('Роль:'))

    local roleBtns = {}
    for i, rKey in ipairs({ 'T', 'H', 'D' }) do
        local rb = makeButton(dlg, false)
        rb:SetSize(112, 26)
        rb:SetPoint('TOPLEFT', dlg, 'TOPLEFT', 14 + (i - 1) * 120, -114)
        rb:SetText(T(ROLE_LABELS[rKey]))
        roleBtns[rKey] = rb
    end

    local slotBtn = makeButton(dlg, false)
    slotBtn:SetSize(352, 26)
    slotBtn:SetPoint('TOPLEFT', dlg, 'TOPLEFT', 14, -148)

    local errLbl = makeLabel(dlg, 11, false, { 1, 0.48, 0.43 })
    errLbl:SetPoint('TOPLEFT', dlg, 'TOPLEFT', 14, -182)
    errLbl:SetWidth(352)
    if errLbl.SetJustifyH then errLbl:SetJustifyH('LEFT') end
    if errLbl.SetWordWrap then errLbl:SetWordWrap(true) end
    errLbl:SetText('')

    local sendBtn = makeButton(dlg, 'primary', { rounded = true })
    sendBtn:SetSize(168, 28)
    sendBtn:SetPoint('BOTTOMLEFT', dlg, 'BOTTOMLEFT', 14, 14)
    sendBtn:SetText(T('Надіслати запрошення'))

    local cancelBtn = makeButton(dlg, nil, { rounded = true })
    cancelBtn:SetSize(168, 28)
    cancelBtn:SetPoint('BOTTOMRIGHT', dlg, 'BOTTOMRIGHT', -14, 14)
    cancelBtn:SetText(T('Скасувати'))
    cancelBtn:SetScript('OnClick', function() dlg:Hide() end)

    local function syncModal()
        local s = ownStatics[selectedIdx] or ownStatics[1]
        local mainCnt = Statics:GetRosterCounts(s)
        local sz = tonumber(s.size) or 20
        local full = mainCnt >= sz
        if full then reserveMode = true end
        stBtn:SetText(string.format('%s (%d/%d)', s.name, mainCnt, sz))
        for rKey, rb in pairs(roleBtns) do
            stylePillButton(rb, selectedRole == rKey)
        end
        stylePillButton(slotBtn, reserveMode)
        slotBtn:SetText(reserveMode and T('Куди: Резерв / заміна') or T('Куди: Основний склад'))
        setBtnEnabled(slotBtn, not full)

        local alreadyIn = Statics:IsInRoster(s.id, fa.name)
        local sent = Statics:GetSentFreeAgentInvite(s.id, fa.name)
        if alreadyIn then
            errLbl:SetText(T('Гравець уже є у складі цього статика.'))
            setBtnEnabled(sendBtn, false)
        elseif sent and (sent.status == 'pending' or sent.status == 'waiting') then
            errLbl:SetText(sent.status == 'waiting' and T('Запрошення вже в черзі та чекає входу гравця.') or T('Запрошення вже надіслано та очікує відповіді.'))
            setBtnEnabled(sendBtn, false)
        elseif not (type(Statics.ResolveOnlineAlias) == 'function' and Statics:ResolveOnlineAlias(fa.name, fa.owner) or Statics:IsPlayerOnline(fa.name)) then
            errLbl:SetText(T('Гравець зараз офлайн — запрошення стане в чергу та дійде при вході.'))
            setBtnEnabled(sendBtn, true)
        else
            errLbl:SetText('')
            setBtnEnabled(sendBtn, true)
        end
    end

    stBtn:SetScript('OnClick', function()
        selectedIdx = (selectedIdx % #ownStatics) + 1
        reserveMode = false
        syncModal()
    end)
    for rKey, rb in pairs(roleBtns) do
        rb:SetScript('OnClick', function()
            selectedRole = rKey
            syncModal()
        end)
    end
    slotBtn:SetScript('OnClick', function()
        reserveMode = not reserveMode
        syncModal()
    end)
    sendBtn:SetScript('OnClick', function()
        local s = ownStatics[selectedIdx] or ownStatics[1]
        local ok, reason = Statics:InviteFreeAgent(fa.name, s.id, { role = selectedRole, reserve = reserveMode })
        if ok then
            dlg:Hide()
            refreshUI()
        else
            errLbl:SetText(tostring(reason or 'error'))
        end
    end)

    syncModal()
    dlg:Show()
end

local faAuthorModal = nil
local function openFreeAgentModal()
    if faAuthorModal then
        faAuthorModal:Hide()
        faAuthorModal = nil
    end
    local c = UIStyle.Colors
    local chars = OldKraken.GuildRosterAlts and OldKraken.GuildRosterAlts.GetOwnCharacters
        and OldKraken.GuildRosterAlts:GetOwnCharacters() or {}
    if #chars == 0 then
        local me = Statics:GetPlayerIdentity() or 'Player'
        local _, classFile = UnitClass and UnitClass('player')
        local lvl = UnitLevel and UnitLevel('player') or 60
        chars = { { name = me, level = lvl, classFile = classFile or 'WARRIOR', isMain = true } }
    end
    local myAgents = type(Statics.GetMyFreeAgents) == 'function' and Statics:GetMyFreeAgents() or {}
    local existing = myAgents[1]
    local defChar = chars[1]
    local draft
    if existing then
        draft = {
            name = existing.name,
            classFile = existing.classFile,
            level = existing.level,
            roles = { unpack(existing.roles or { 'D' }) },
            days = { unpack(existing.days or { 'Сб', 'Нд' }) },
            timeStart = existing.timeStart or '19:00',
            timeEnd = existing.timeEnd or '23:00',
            style = existing.style or 'progress',
            note = existing.note or '',
        }
    else
        draft = {
            name = defChar.name,
            classFile = defChar.classFile,
            level = defChar.level,
            roles = { 'D' },
            days = { 'Сб', 'Нд' },
            timeStart = '19:00',
            timeEnd = '23:00',
            style = 'progress',
            note = '',
        }
    end

    local dlg = CreateFrame('Frame', 'OldKrakenStaticsFaAuthorDialog', UIParent)
    dlg:SetSize(520, 418)
    dlg:SetPoint('CENTER')
    dlg:EnableMouse(true)
    dlg:SetMovable(true)
    dlg:SetClampedToScreen(true)
    dlg:RegisterForDrag('LeftButton')
    dlg:SetScript('OnDragStart', dlg.StartMoving)
    dlg:SetScript('OnDragStop', dlg.StopMovingOrSizing)
    UIStyle.Window(dlg)
    dlg:SetFrameStrata('FULLSCREEN_DIALOG')
    dlg:SetFrameLevel(100)
    if dlg.SetScale then dlg:SetScale(getHubScale()) end
    registerSpecialFrame('OldKrakenStaticsFaAuthorDialog')
    faAuthorModal = dlg

    local hdr = makeLabel(dlg, 14, true, c.brandGold)
    hdr:SetPoint('TOPLEFT', dlg, 'TOPLEFT', 16, -8)
    hdr:SetText(T('Моя анкета фрі-агента'))

    local closeBtn = makeButton(dlg, nil, { rounded = true })
    closeBtn:SetSize(22, 22)
    closeBtn:SetPoint('TOPRIGHT', dlg, 'TOPRIGHT', -8, -4)
    closeBtn:SetText('×')
    closeBtn:SetScript('OnClick', function() dlg:Hide() end)

    local sub = makeLabel(dlg, 11, false, c.mutedText)
    sub:SetPoint('TOPLEFT', dlg, 'TOPLEFT', 16, -42)
    sub:SetText(T('РЛ бачитимуть вашу анкету на вітрині та зможуть запросити у статик.'))

    -- Character picker
    local chLbl = makeLabel(dlg, 11, false, c.mutedText)
    chLbl:SetPoint('TOPLEFT', dlg, 'TOPLEFT', 16, -68)
    chLbl:SetText(T('Персонаж:'))

    local saveBtn = nil
    local function sameSet(a, b)
        local listA, listB = a or {}, b or {}
        if #listA ~= #listB then return false end
        local seen = {}
        for _, v in ipairs(listA) do seen[v] = true end
        for _, v in ipairs(listB) do
            if not seen[v] then return false end
        end
        return true
    end
    local function hasDraftChanges()
        if not existing then return true end
        if draft.name ~= existing.name then return true end
        if draft.timeStart ~= (existing.timeStart or '19:00') then return true end
        if draft.timeEnd ~= (existing.timeEnd or '23:00') then return true end
        if draft.style ~= (existing.style or 'progress') then return true end
        if (draft.note or '') ~= (existing.note or '') then return true end
        if not sameSet(draft.roles, existing.roles or { 'D' }) then return true end
        if not sameSet(draft.days, existing.days or { 'Сб', 'Нд' }) then return true end
        return false
    end
    local function syncSaveBtn()
        if saveBtn then setBtnEnabled(saveBtn, hasDraftChanges()) end
    end

    local chIdx = 1
    for i, ch in ipairs(chars) do
        if ch.name == draft.name then chIdx = i; break end
    end
    local chBtn = makeButton(dlg, nil, { rounded = true })
    chBtn:SetSize(230, 26)
    chBtn:SetPoint('TOPLEFT', dlg, 'TOPLEFT', 16, -84)
    local function updateChText()
        local ch = chars[chIdx] or { name = draft.name, classFile = draft.classFile, level = draft.level }
        chBtn:SetText(string.format('%s (%d %s)', ch.name, tonumber(ch.level) or 60, ch.classFile or ''))
    end
    updateChText()
    chBtn:SetScript('OnClick', function()
        if #chars <= 1 then return end
        chIdx = (chIdx % #chars) + 1
        local ch = chars[chIdx]
        draft.name = ch.name
        draft.classFile = ch.classFile
        draft.level = ch.level
        updateChText()
        syncSaveBtn()
    end)

    -- Roles multi-select
    local rLbl = makeLabel(dlg, 11, false, c.mutedText)
    rLbl:SetPoint('TOPLEFT', dlg, 'TOPLEFT', 262, -68)
    rLbl:SetText(T('Готові ролі (можна кілька):'))

    local function hasVal(list, v)
        for _, x in ipairs(list) do
            if x == v then return true end
        end
        return false
    end
    local function toggleVal(list, v)
        for i, x in ipairs(list) do
            if x == v then
                if #list > 1 then table.remove(list, i) end
                return
            end
        end
        list[#list + 1] = v
    end

    local roleBtns = {}
    for i, rKey in ipairs({ 'T', 'H', 'D' }) do
        local rb = makeButton(dlg, false)
        rb:SetSize(76, 26)
        rb:SetPoint('TOPLEFT', dlg, 'TOPLEFT', 262 + (i - 1) * 82, -84)
        rb:SetText(T(ROLE_LABELS[rKey]))
        roleBtns[rKey] = rb
    end

    -- Days
    local dLbl = makeLabel(dlg, 11, false, c.mutedText)
    dLbl:SetPoint('TOPLEFT', dlg, 'TOPLEFT', 16, -122)
    dLbl:SetText(T('Зручні дні тижня:'))

    local dayBtns = {}
    for i, dName in ipairs(DAYS_ORDER) do
        local db = makeButton(dlg, false)
        db:SetSize(64, 24)
        db:SetPoint('TOPLEFT', dlg, 'TOPLEFT', 16 + (i - 1) * 70, -138)
        db:SetText(T(dName))
        dayBtns[dName] = db
    end

    -- Time dropdowns (same 3-column TIME_OPTIONS menu as Static author) + style
    local tLbl = makeLabel(dlg, 11, false, c.mutedText)
    tLbl:SetPoint('TOPLEFT', dlg, 'TOPLEFT', 16, -174)
    tLbl:SetText(T('Час (від–до):'))

    local modalMenus = {}
    local function closeModalMenus(except)
        for _, m in ipairs(modalMenus) do
            if m ~= except and m.IsShown and m:IsShown() then m:Hide() end
        end
    end

    local tStartBtn = makeSelectButton(dlg, 72, 26)
    tStartBtn:SetPoint('TOPLEFT', dlg, 'TOPLEFT', 16, -190)
    local tStartLbl = makeLabel(tStartBtn, 12, false, c.text)
    tStartLbl:SetPoint('LEFT', tStartBtn, 'LEFT', 6, 0)
    tStartLbl:SetPoint('RIGHT', tStartBtn, 'RIGHT', -18, 0)
    tStartLbl:SetJustifyH('CENTER')
    tStartLbl:SetText(draft.timeStart)

    local tStartMenu = buildFlatMenu(dlg, tStartBtn, 188, TIME_OPTIONS, function() return draft.timeStart end, function(val)
        draft.timeStart = val
        tStartLbl:SetText(val)
        syncSaveBtn()
    end, 3, modalMenus)
    if tStartMenu.SetFrameStrata then tStartMenu:SetFrameStrata('FULLSCREEN_DIALOG') end
    if tStartMenu.SetFrameLevel then tStartMenu:SetFrameLevel(120) end
    tStartBtn:SetScript('OnClick', function()
        local show = not tStartMenu:IsShown()
        closeModalMenus(tStartMenu)
        if show then tStartMenu:Show() else tStartMenu:Hide() end
    end)

    local dashLbl = makeLabel(dlg, 12, false, c.mutedText)
    dashLbl:SetPoint('LEFT', tStartBtn, 'RIGHT', 6, 0)
    dashLbl:SetText('–')

    local tEndBtn = makeSelectButton(dlg, 72, 26)
    tEndBtn:SetPoint('LEFT', dashLbl, 'RIGHT', 6, 0)
    local tEndLbl = makeLabel(tEndBtn, 12, false, c.text)
    tEndLbl:SetPoint('LEFT', tEndBtn, 'LEFT', 6, 0)
    tEndLbl:SetPoint('RIGHT', tEndBtn, 'RIGHT', -18, 0)
    tEndLbl:SetJustifyH('CENTER')
    tEndLbl:SetText(draft.timeEnd)

    local tEndMenu = buildFlatMenu(dlg, tEndBtn, 188, TIME_OPTIONS, function() return draft.timeEnd end, function(val)
        draft.timeEnd = val
        tEndLbl:SetText(val)
        syncSaveBtn()
    end, 3, modalMenus)
    if tEndMenu.SetFrameStrata then tEndMenu:SetFrameStrata('FULLSCREEN_DIALOG') end
    if tEndMenu.SetFrameLevel then tEndMenu:SetFrameLevel(120) end
    tEndBtn:SetScript('OnClick', function()
        local show = not tEndMenu:IsShown()
        closeModalMenus(tEndMenu)
        if show then tEndMenu:Show() else tEndMenu:Hide() end
    end)

    local stLbl = makeLabel(dlg, 11, false, c.mutedText)
    stLbl:SetPoint('TOPLEFT', dlg, 'TOPLEFT', 230, -174)
    stLbl:SetText(T('Формат:'))

    local styleBtns = {}
    for i, opt in ipairs(STYLE_OPTIONS) do
        local sb = makeButton(dlg, false)
        sb:SetSize(86, 26)
        sb:SetPoint('TOPLEFT', dlg, 'TOPLEFT', 230 + (i - 1) * 92, -190)
        sb:SetText(T(opt.label))
        styleBtns[opt.value] = sb
    end

    local function syncPills()
        for rKey, rb in pairs(roleBtns) do stylePillButton(rb, hasVal(draft.roles, rKey)) end
        for dName, db in pairs(dayBtns) do stylePillButton(db, hasVal(draft.days, dName)) end
        for val, sb in pairs(styleBtns) do stylePillButton(sb, draft.style == val) end
        syncSaveBtn()
    end
    for rKey, rb in pairs(roleBtns) do
        rb:SetScript('OnClick', function() toggleVal(draft.roles, rKey); syncPills() end)
    end
    for dName, db in pairs(dayBtns) do
        db:SetScript('OnClick', function() toggleVal(draft.days, dName); syncPills() end)
    end
    for val, sb in pairs(styleBtns) do
        sb:SetScript('OnClick', function() draft.style = val; syncPills() end)
    end
    syncPills()

    -- Note (multi-line panel, matching static application note box)
    local nLbl = makeLabel(dlg, 11, false, c.mutedText)
    nLbl:SetPoint('TOPLEFT', dlg, 'TOPLEFT', 16, -228)
    nLbl:SetText(T('Коментар для РЛів:'))

    local noteCounter = makeLabel(dlg, 11, false, c.mutedText)
    noteCounter:SetPoint('TOPRIGHT', dlg, 'TOPRIGHT', -16, -228)
    noteCounter:SetText(string.format('%d / 150 B', #(draft.note or '')))

    local notePanel = CreateFrame('Frame', nil, dlg)
    notePanel:SetSize(488, 68)
    notePanel:SetPoint('TOPLEFT', dlg, 'TOPLEFT', 16, -246)
    UIStyle.Panel(notePanel, 0, 0, 488, 68)
    notePanel:EnableMouse(true)

    local noteBox = CreateFrame('EditBox', nil, notePanel)
    noteBox:SetPoint('TOPLEFT', notePanel, 'TOPLEFT', 8, -6)
    noteBox:SetPoint('BOTTOMRIGHT', notePanel, 'BOTTOMRIGHT', -8, 6)
    noteBox:SetWidth(472)
    noteBox:SetMultiLine(true)
    noteBox:SetAutoFocus(false)
    noteBox:SetMaxBytes(150)
    if UIStyle.Font then UIStyle.Font(noteBox, 12) end
    noteBox:SetTextColor(c.text[1], c.text[2], c.text[3])
    noteBox:SetText(draft.note or '')
    noteBox:SetScript('OnEnterPressed', function(self) self:ClearFocus() end)
    noteBox:SetScript('OnEscapePressed', function(self) self:ClearFocus() end)
    noteBox:SetScript('OnTextChanged', function(self)
        local raw = self:GetText() or ''
        local clean = Statics:TrimUtf8(raw:gsub('[\r\n]+', ' '), 150)
        if clean ~= raw and (raw:find('[\r\n]') or raw:find('[%z\1-\31\127]') or #raw > 150) then
            self:SetText(clean)
        end
        draft.note = clean
        noteCounter:SetText(string.format('%d / 150 B', #clean))
        syncSaveBtn()
    end)
    notePanel:SetScript('OnMouseDown', function() noteBox:SetFocus() end)

    local errLbl = makeLabel(dlg, 11, false, { 1, 0.48, 0.43 })
    errLbl:SetPoint('TOPLEFT', dlg, 'TOPLEFT', 16, -322)
    errLbl:SetWidth(488)
    if errLbl.SetJustifyH then errLbl:SetJustifyH('LEFT') end
    if errLbl.SetWordWrap then errLbl:SetWordWrap(true) end
    errLbl:SetText('')

    saveBtn = makeButton(dlg, 'primary', { rounded = true })
    saveBtn:SetSize(176, 28)
    saveBtn:SetPoint('BOTTOMLEFT', dlg, 'BOTTOMLEFT', 16, 16)
    saveBtn:SetText(existing and T('Зберегти зміни') or T('Опублікувати анкету'))
    syncSaveBtn()
    saveBtn:SetScript('OnClick', function()
        local ok, reason = Statics:PublishFreeAgent(draft)
        if ok then
            dlg:Hide()
            refreshUI()
        else
            if reason == 'invalid_time' then
                errLbl:SetText(T('Невірний формат часу. Вкажіть ГГ:ХХ (напр. 19:00).'))
            else
                errLbl:SetText(tostring(reason or 'error'))
            end
        end
    end)

    if #myAgents > 0 then
        local remBtn = makeButton(dlg, 'danger', { rounded = true })
        remBtn:SetSize(148, 28)
        remBtn:SetPoint('LEFT', saveBtn, 'RIGHT', 10, 0)
        remBtn:SetText(T('Зняти з вітрини'))
        remBtn:SetScript('OnClick', function()
            Statics:RemoveFreeAgent(draft.name)
            dlg:Hide()
            refreshUI()
        end)
    end

    local cancelBtn = makeButton(dlg, nil, { rounded = true })
    cancelBtn:SetSize(110, 28)
    cancelBtn:SetPoint('BOTTOMRIGHT', dlg, 'BOTTOMRIGHT', -16, 16)
    cancelBtn:SetText(T('Скасувати'))
    cancelBtn:SetScript('OnClick', function() dlg:Hide() end)

    dlg:Show()
end

local function renderFreeAgents()
    local c = UIStyle.Colors
    local filterBar = track(CreateFrame('Frame', nil, pageFrame))
    filterBar:SetSize(CONTENT_W, 44)
    filterBar:SetPoint('TOPLEFT', pageFrame, 'TOPLEFT', 0, -((baseTopOffset or 47) + 2))
    UIStyle.Panel(filterBar, 0, 0, CONTENT_W, 44)

    local filterLbl = makeLabel(filterBar, 12, false, c.mutedText)
    filterLbl:SetPoint('LEFT', filterBar, 'LEFT', 12, 0)
    filterLbl:SetText(T('Роль:'))

    local rx = 56
    for _, rKey in ipairs({ 'T', 'H', 'D' }) do
        local rBtn = makeButton(filterBar, false)
        rBtn:SetSize(74, 28)
        rBtn:SetPoint('LEFT', filterBar, 'LEFT', rx, 0)
        stylePillButton(rBtn, faFilters.role == rKey)
        rBtn:SetText(T(ROLE_LABELS[rKey]))
        rBtn:SetScript('OnClick', function()
            if faFilters.role == rKey then
                faFilters.role = nil
            else
                faFilters.role = rKey
            end
            refreshUI()
        end)
        rx = rx + 80
    end

    local onlineBtn = makeButton(filterBar, false)
    onlineBtn:SetSize(112, 28)
    onlineBtn:SetPoint('LEFT', filterBar, 'LEFT', rx + 4, 0)
    stylePillButton(onlineBtn, faFilters.onlineOnly)
    onlineBtn:SetText(T('Лише онлайн'))
    onlineBtn:SetScript('OnClick', function()
        faFilters.onlineOnly = not faFilters.onlineOnly
        refreshUI()
    end)

    local myAgents = type(Statics.GetMyFreeAgents) == 'function' and Statics:GetMyFreeAgents() or {}
    local myBtn = makeButton(filterBar, 'primary', { rounded = true })
    myBtn:SetSize(148, 28)
    myBtn:SetPoint('RIGHT', filterBar, 'RIGHT', -10, 0)
    myBtn:SetText(#myAgents > 0 and T('Моя анкета') or T('+ Моя анкета'))
    myBtn:SetScript('OnClick', function()
        openFreeAgentModal()
    end)

    local invites = type(Statics.GetMyFreeAgentInvites) == 'function' and Statics:GetMyFreeAgentInvites() or {}
    local pendingInvCount = 0
    for _, inv in ipairs(invites) do
        if inv.status == 'pending' then pendingInvCount = pendingInvCount + 1 end
    end
    local invBtn = makeButton(filterBar, false)
    invBtn:SetSize(164, 28)
    invBtn:SetPoint('RIGHT', myBtn, 'LEFT', -8, 0)
    stylePillButton(invBtn, showFaInvites)
    invBtn:SetText(string.format(T('Запрошення (%d)'), pendingInvCount))
    invBtn:SetScript('OnClick', function()
        showFaInvites = not showFaInvites
        refreshUI()
    end)

    local cursorY = 0
    if showFaInvites then
        local panelH = math.max(54, 22 + #invites * 28)
        local invPanel = track(CreateFrame('Frame', nil, scrollChild))
        invPanel:SetSize(CONTENT_W, panelH)
        invPanel:SetPoint('TOPLEFT', scrollChild, 'TOPLEFT', 0, cursorY)
        UIStyle.Panel(invPanel, 0, 0, CONTENT_W, panelH)
        if #invites == 0 then
            local empty = makeLabel(invPanel, 12, false, c.mutedText)
            empty:SetPoint('CENTER')
            empty:SetText(T('Поки немає вхідних запрошень у статики.'))
        else
            for idx, inv in ipairs(invites) do
                local rowY = -10 - (idx - 1) * 28
                local lbl = makeLabel(invPanel, 12, false, c.text)
                lbl:SetPoint('TOPLEFT', invPanel, 'TOPLEFT', 12, rowY - 3)
                lbl:SetPoint('TOPRIGHT', invPanel, 'TOPRIGHT', -212, rowY - 3)
                if lbl.SetJustifyH then lbl:SetJustifyH('LEFT') end
                if lbl.SetWordWrap then lbl:SetWordWrap(false) end
                local slotTxt = inv.reserve and T('Резерв') or T('Основа')
                lbl:SetText(string.format('%s · РЛ: %s · %s (%s)', inv.staticName or inv.staticId, inv.rl or '', T(ROLE_LABELS[inv.role] or 'DPS'), slotTxt))

                if inv.status == 'pending' then
                    local accBtn = makeButton(invPanel, 'primary', { rounded = true })
                    accBtn:SetSize(92, 22)
                    accBtn:SetPoint('TOPRIGHT', invPanel, 'TOPRIGHT', -110, rowY)
                    accBtn:SetText(T('Прийняти'))
                    accBtn:SetScript('OnClick', function()
                        Statics:RespondFreeAgentInvite(inv.id, true)
                        refreshUI()
                    end)
                    local decBtn = makeButton(invPanel, nil, { rounded = true })
                    decBtn:SetSize(92, 22)
                    decBtn:SetPoint('TOPRIGHT', invPanel, 'TOPRIGHT', -12, rowY)
                    decBtn:SetText(T('Відхилити'))
                    decBtn:SetScript('OnClick', function()
                        Statics:RespondFreeAgentInvite(inv.id, false)
                        refreshUI()
                    end)
                else
                    local stLbl = makeLabel(invPanel, 12, true, statusColor(inv.status, c))
                    stLbl:SetPoint('TOPRIGHT', invPanel, 'TOPRIGHT', -16, rowY - 3)
                    stLbl:SetText(T(STATUS_LABELS[inv.status] or inv.status))
                end
            end
        end
        cursorY = cursorY - panelH - 12
    end

    local list = type(Statics.GetFreeAgents) == 'function' and Statics:GetFreeAgents(faFilters) or {}
    local ownStatics = getMyOwnedStatics()
    local me = Statics:GetPlayerIdentity()

    if #list == 0 then
        local emptyPanel = track(CreateFrame('Frame', nil, scrollChild))
        emptyPanel:SetSize(CONTENT_W, 120)
        emptyPanel:SetPoint('TOPLEFT', scrollChild, 'TOPLEFT', 0, cursorY)
        UIStyle.Panel(emptyPanel, 0, 0, CONTENT_W, 120)
        local emptyLbl = makeLabel(emptyPanel, 13, false, c.mutedText)
        emptyLbl:SetPoint('CENTER')
        emptyLbl:SetWidth(CONTENT_W - 24)
        if emptyLbl.SetJustifyH then emptyLbl:SetJustifyH('CENTER') end
        if emptyLbl.SetWordWrap then emptyLbl:SetWordWrap(true) end
        emptyLbl:SetText(T('Поки немає вільних агентів за обраними фільтрами. Натисніть «+ Моя анкета», щоб опублікувати свою.'))
        scrollChild:SetHeight(math.abs(cursorY) + 140)
        return
    end

    local FA_CARD_H = 152
    for idx, fa in ipairs(list) do
        local col = (idx - 1) % 2
        local row = math.floor((idx - 1) / 2)
        local x = col * (CARD_W + CARD_GAP)
        local y = cursorY - row * (FA_CARD_H + CARD_GAP)

        local card = track(CreateFrame('Frame', nil, scrollChild))
        card:SetSize(CARD_W, FA_CARD_H)
        card:SetPoint('TOPLEFT', scrollChild, 'TOPLEFT', x, y)
        UIStyle.Panel(card, 0, 0, CARD_W, FA_CARD_H)

        local onlineAlias = type(Statics.ResolveOnlineAlias) == 'function'
            and Statics:ResolveOnlineAlias(fa.name, fa.owner)
            or (Statics:IsPlayerOnline(fa.name) and fa.name or nil)
        local isOwnFa = (fa.owner == me or fa.name == me)
            or (type(Statics.IsSameAltGroup) == 'function' and (Statics:IsSameAltGroup(me, fa.name) or (fa.owner and Statics:IsSameAltGroup(me, fa.owner))))

        local dot = card:CreateTexture(nil, 'ARTWORK')
        dot:SetSize(9, 9)
        dot:SetPoint('TOPLEFT', card, 'TOPLEFT', 12, -14)
        dot:SetTexture(onlineAlias and ONLINE_TEX or OFFLINE_TEX)

        local ilvlVal = tonumber(fa.ilvl) and math.floor(fa.ilvl) or nil
        local hasIlvl = ilvlVal and ilvlVal > 0

        local nameLbl = makeLabel(card, 14, true, c.text)
        nameLbl:SetPoint('LEFT', dot, 'RIGHT', 6, 0)
        nameLbl:SetWidth(226)
        nameLbl:SetJustifyH('LEFT')
        local nameText = coloredName(fa.name, fa.classFile)
        if hasIlvl then
            nameText = nameText .. string.format(' |cff9aa5b4· ilvl: %d|r', ilvlVal)
        end
        nameLbl:SetText(nameText)

        local styleColor = STYLE_COLORS[fa.style] or c.brandGold
        local styleBadgeFrame
        if type(UIStyle.PillBadge) == 'function' then
            styleBadgeFrame = UIStyle.PillBadge(card, T(STYLE_LABELS[fa.style] or 'Прогрес'), 'neutral', {
                width = 84, height = 22, fontSize = 11, bold = true, rounded = true,
                customColors = { neutral = {styleColor[1], styleColor[2], styleColor[3], 1} },
            })
            if type(styleBadgeFrame.fillParts) == 'table' then
                for _, t in ipairs(styleBadgeFrame.fillParts) do t:SetVertexColor(styleColor[1], styleColor[2], styleColor[3], 0.12) end
            end
            if type(styleBadgeFrame.ringParts) == 'table' then
                for _, t in ipairs(styleBadgeFrame.ringParts) do t:SetVertexColor(styleColor[1], styleColor[2], styleColor[3], 0.50) end
            end
        else
            styleBadgeFrame = UIStyle.PanelFrame(card, 'panelEdge')
            styleBadgeFrame:SetSize(84, 22)
            tintBorder(styleBadgeFrame, styleColor, 0.35)
            local styleBadge = makeLabel(styleBadgeFrame, 11, true, styleColor)
            styleBadge:SetPoint('CENTER')
            styleBadge:SetText(T(STYLE_LABELS[fa.style] or 'Прогрес'))
        end
        styleBadgeFrame:SetPoint('TOPRIGHT', card, 'TOPRIGHT', -12, -10)

        local armoryBtn = makeButton(card, nil, { rounded = true })
        armoryBtn:SetSize(58, 22)
        armoryBtn:SetPoint('RIGHT', styleBadgeFrame, 'LEFT', -6, 0)
        tintBorder(armoryBtn, c.selEdge or c.text, 0.55)
        armoryBtn:SetText(T('Armory'))
        armoryBtn:SetScript('OnClick', function()
            showArmoryDialog(fa.name)
        end)

        local faMediaBase = 'Interface\\AddOns\\' .. (OldKraken and OldKraken.name or 'OldKraken') .. '\\Media\\'
        local faRoleIconIndex = { T = 0, H = 1, D = 2, tank = 0, healer = 1, dps = 2, flex = 3 }
        local roleX = 12
        for _, rKey in ipairs(fa.roles or {}) do
            local rc = ROLE_COLORS[rKey] or c.text
            local rIdx = faRoleIconIndex[rKey] or 3
            local rLabel = T(ROLE_LABELS[rKey] or rKey)
            local badge = CreateFrame('Frame', nil, card)
            badge:SetSize(22, 22)
            badge:SetPoint('TOPLEFT', card, 'TOPLEFT', roleX, -35)
            badge.fill = badge:CreateTexture(nil, 'BACKGROUND')
            badge.fill:SetAllPoints(badge)
            badge.fill:SetTexture(faMediaBase .. 'PillFill.tga')
            badge.fill:SetVertexColor(rc[1] * 0.22, rc[2] * 0.22, rc[3] * 0.22, 0.96)
            badge.border = badge:CreateTexture(nil, 'BORDER')
            badge.border:SetAllPoints(badge)
            badge.border:SetTexture(faMediaBase .. 'PillRing.tga')
            badge.border:SetVertexColor(rc[1], rc[2], rc[3], 0.88)
            badge.icon = badge:CreateTexture(nil, 'OVERLAY')
            badge.icon:SetPoint('CENTER')
            badge.icon:SetSize(13, 13)
            badge.icon:SetTexture(faMediaBase .. 'RoleIcons.tga')
            badge.icon:SetTexCoord(rIdx / 4, (rIdx + 1) / 4, 0, 1)
            badge.icon:SetVertexColor(0.95, 0.96, 0.98, 1)
            badge:EnableMouse(true)
            badge:SetScript('OnEnter', function(self)
                if not GameTooltip then return end
                GameTooltip:SetOwner(self, 'ANCHOR_TOP')
                GameTooltip:SetText(rLabel)
                GameTooltip:Show()
            if OldKraken.UIStyle and type(OldKraken.UIStyle.ApplyTooltipFont) == 'function' then OldKraken.UIStyle.ApplyTooltipFont(GameTooltip) end
            end)
            badge:SetScript('OnLeave', function() if GameTooltip then GameTooltip:Hide() end end)
            roleX = roleX + 27
        end

        local schedLbl = makeLabel(card, 11, false, c.mutedText)
        schedLbl:SetPoint('TOPRIGHT', card, 'TOPRIGHT', -12, -39)
        schedLbl:SetJustifyH('RIGHT')
        schedLbl:SetText(string.format('%s · %s–%s', formatDays(fa.days), fa.timeStart or '', fa.timeEnd or ''))

        local noteBox = makeRecessedBox(card)
        noteBox:SetSize(CARD_W - 24, 44)
        noteBox:SetPoint('TOPLEFT', card, 'TOPLEFT', 12, -62)
        if noteBox.SetClipsChildren then noteBox:SetClipsChildren(true) end
        local noteLbl = makeLabel(noteBox, 11, false, c.text)
        noteLbl:SetPoint('TOPLEFT', noteBox, 'TOPLEFT', 8, -5)
        noteLbl:SetPoint('BOTTOMRIGHT', noteBox, 'BOTTOMRIGHT', -8, 5)
        noteLbl:SetJustifyH('LEFT')
        noteLbl:SetJustifyV('TOP')
        noteLbl:SetWordWrap(true)
        local hasNote = fa.note and fa.note ~= ''
        noteLbl:SetText(hasNote and fa.note or T('Без коментаря'))
        if not hasNote then
            noteLbl:SetTextColor(c.mutedText[1], c.mutedText[2], c.mutedText[3])
        elseif GameTooltip then
            noteBox:EnableMouse(true)
            noteBox:SetScript('OnEnter', function(self)
                if not (noteLbl.IsTruncated and noteLbl:IsTruncated()) then return end
                GameTooltip:SetOwner(self, 'ANCHOR_TOP')
                GameTooltip:SetText(fa.name or '')
                GameTooltip:AddLine(fa.note, 1, 1, 1, true)
                GameTooltip:Show()
            if OldKraken.UIStyle and type(OldKraken.UIStyle.ApplyTooltipFont) == 'function' then OldKraken.UIStyle.ApplyTooltipFont(GameTooltip) end
            end)
            noteBox:SetScript('OnLeave', function()
                if GameTooltip then GameTooltip:Hide() end
            end)
        end

        local wBtn = makeButton(card, nil, { rounded = true })
        wBtn:SetSize(188, 26)
        wBtn:SetPoint('BOTTOMLEFT', card, 'BOTTOMLEFT', 12, 10)
        local isAltOnline = onlineAlias ~= nil and onlineAlias ~= fa.name
        wBtn:SetText(isAltOnline and T('Шепнути (твінк)') or (onlineAlias and T('Шепнути') or T('Офлайн')))
        setBtnEnabled(wBtn, onlineAlias ~= nil and not isOwnFa)
        if isAltOnline and GameTooltip then
            wBtn:SetScript('OnEnter', function(self)
                GameTooltip:SetOwner(self, 'ANCHOR_TOP')
                GameTooltip:SetText(fa.name or '')
                GameTooltip:AddLine(string.format(T('Зараз онлайн на персонажі: %s'), tostring(onlineAlias)), 1, 1, 1, true)
                GameTooltip:Show()
            if OldKraken.UIStyle and type(OldKraken.UIStyle.ApplyTooltipFont) == 'function' then OldKraken.UIStyle.ApplyTooltipFont(GameTooltip) end
            end)
            wBtn:SetScript('OnLeave', function()
                if GameTooltip then GameTooltip:Hide() end
            end)
        end
        wBtn:SetScript('OnClick', function()
            if onlineAlias then
                local msg = isAltOnline
                    and string.format(T('Привіт! Пишу щодо анкети фрі-агента (%s) в Old Kraken...'), fa.name or '')
                    or T('Привіт! Бачу твою анкету фрі-агента в Old Kraken...')
                openWhisperTo(onlineAlias, msg)
            end
        end)

        local invCardBtn = makeButton(card, 'primary', { rounded = true })
        invCardBtn:SetSize(204, 26)
        invCardBtn:SetPoint('BOTTOMRIGHT', card, 'BOTTOMRIGHT', -12, 10)
        if isOwnFa then
            invCardBtn:SetText(T('Редагувати анкету'))
            invCardBtn:SetScript('OnClick', function()
                openFreeAgentModal()
            end)
        elseif #ownStatics == 0 then
            invCardBtn:SetText(T('Запросити в статик'))
            setBtnEnabled(invCardBtn, false)
        else
            local singleStatic = (#ownStatics == 1) and ownStatics[1] or nil
            local sentInv = singleStatic and type(Statics.GetSentFreeAgentInvite) == 'function'
                and Statics:GetSentFreeAgentInvite(singleStatic.id, fa.name) or nil
            local inSingleRoster = singleStatic and Statics:IsInRoster(singleStatic.id, fa.name)
            if inSingleRoster then
                invCardBtn:SetText(T('У складі статика'))
                setBtnEnabled(invCardBtn, false)
            elseif sentInv and sentInv.status == 'waiting' then
                invCardBtn:SetText(T('Запрошено (чекає входу)'))
                setBtnEnabled(invCardBtn, false)
            elseif sentInv and sentInv.status == 'pending' then
                invCardBtn:SetText(T('Запрошено (очікує)'))
                setBtnEnabled(invCardBtn, false)
            elseif sentInv and sentInv.status == 'declined' then
                invCardBtn:SetText(T('Відхилено · ще раз'))
                invCardBtn:SetScript('OnClick', function()
                    openInviteModal(fa, ownStatics)
                end)
            else
                invCardBtn:SetText(T('Запросити в статик'))
                invCardBtn:SetScript('OnClick', function()
                    openInviteModal(fa, ownStatics)
                end)
            end
        end
    end

    local rows = math.ceil(#list / 2)
    scrollChild:SetHeight(math.abs(cursorY) + rows * (FA_CARD_H + CARD_GAP) + 20)
end

local externalRotationTarget = nil
local externalRotationReturnPage = nil

local function getActiveRotationStatic()
    if type(externalRotationTarget) == 'table' then
        return externalRotationTarget
    end
    local s = selectedStaticId and Statics:GetStatic(selectedStaticId) or nil
    if s then return s end
    return nil
end

local function ensureRotationGhost()
    if rotationGhostFrame then return rotationGhostFrame end
    local ghost = CreateFrame('Frame', nil, UIParent)
    ghost:SetSize(210, 26)
    ghost:SetFrameStrata('TOOLTIP')
    ghost:EnableMouse(false)
    local bg = ghost:CreateTexture(nil, 'BACKGROUND')
    bg:SetAllPoints(ghost)
    if bg.SetColorTexture then
        bg:SetColorTexture(0.102, 0.141, 0.302, 0.94)
    else
        bg:SetTexture(0.102, 0.141, 0.302, 0.94)
    end
    local lbl = makeLabel(ghost, 12, true, { 1, 1, 1 })
    lbl:SetPoint('LEFT', ghost, 'LEFT', 8, 0)
    lbl:SetPoint('RIGHT', ghost, 'RIGHT', -8, 0)
    lbl:SetJustifyH('LEFT')
    ghost.label = lbl
    ghost:Hide()
    rotationGhostFrame = ghost
    return ghost
end

local function showRotationExportPopup(discordText, tsvText, targetStatic, onImported)
    local c = UIStyle.Colors
    if not rotationExportPopup then
        local box = CreateFrame('Frame', 'OldKrakenRotationExportPopup', UIParent)
        box:SetSize(660, 380)
        box:SetPoint('CENTER', UIParent, 'CENTER', 0, 20)
        box:SetFrameStrata('DIALOG')
        box:SetMovable(true)
        box:SetClampedToScreen(true)
        box:EnableMouse(true)
        box:RegisterForDrag('LeftButton')
        box:SetScript('OnDragStart', function(self) self:StartMoving() end)
        box:SetScript('OnDragStop', function(self) self:StopMovingOrSizing() end)
        UIStyle.Panel(box, 0, 0, 660, 380)

        local title = makeLabel(box, 14, true, c.brandGold)
        title:SetPoint('TOPLEFT', box, 'TOPLEFT', 14, -12)
        title:SetText(T('Експорт / Імпорт'))

        local closeBtn = makeButton(box, nil, { rounded = true })
        closeBtn:SetSize(22, 22)
        closeBtn:SetPoint('TOPRIGHT', box, 'TOPRIGHT', -10, -10)
        closeBtn:SetText('×')
        closeBtn:SetScript('OnClick', function() box:Hide() end)

        local tabDiscord = makeButton(box, nil, { rounded = true })
        tabDiscord:SetSize(92, 22)
        tabDiscord:SetPoint('LEFT', title, 'RIGHT', 14, 0)
        tabDiscord:SetText('Discord')

        local tabTsv = makeButton(box, nil, { rounded = true })
        tabTsv:SetSize(118, 22)
        tabTsv:SetPoint('LEFT', tabDiscord, 'RIGHT', 6, 0)
        tabTsv:SetText(T('Таблиця (TSV)'))

        local tabImport = makeButton(box, nil, { rounded = true })
        tabImport:SetSize(118, 22)
        tabImport:SetPoint('LEFT', tabTsv, 'RIGHT', 6, 0)
        tabImport:SetText(T('Імпорт (TSV)'))

        local ebHolder = makeRecessedBox(box)
        ebHolder:SetPoint('TOPLEFT', box, 'TOPLEFT', 14, -40)
        ebHolder:SetPoint('BOTTOMRIGHT', box, 'BOTTOMRIGHT', -14, 42)

        local scroll = CreateFrame('ScrollFrame', 'OldKrakenRotationExportScroll', ebHolder, 'UIPanelScrollFrameTemplate')
        scroll:SetPoint('TOPLEFT', ebHolder, 'TOPLEFT', 8, -8)
        scroll:SetPoint('BOTTOMRIGHT', ebHolder, 'BOTTOMRIGHT', -26, 8)
        if UIStyle.ScrollBar then
            UIStyle.ScrollBar(scroll)
        end
        if scroll.EnableMouseWheel then scroll:EnableMouseWheel(true) end

        local eb = CreateFrame('EditBox', nil, scroll)
        eb:SetWidth(588)
        eb:SetHeight(280)
        eb:SetMultiLine(true)
        eb:SetAutoFocus(false)
        if eb.EnableKeyboard then eb:EnableKeyboard(true) end
        if eb.EnableMouse then eb:EnableMouse(true) end
        if eb.SetTextInsets then eb:SetTextInsets(4, 4, 2, 2) end
        if UIStyle.Font then UIStyle.Font(eb, 11, false) end
        eb:SetTextColor(c.text[1], c.text[2], c.text[3])
        eb:SetScript('OnEscapePressed', function() box:Hide() end)
        local function setHolderFocused(focused)
            if not ebHolder or type(ebHolder.SetBackdropBorderColor) ~= 'function' then return end
            if focused then
                local edge = c.selEdge or { 0.478, 0.541, 0.980, 1 }
                ebHolder:SetBackdropBorderColor(edge[1], edge[2], edge[3], edge[4] or 1)
            else
                local edge = c.panelEdge or { 0.16, 0.21, 0.29, 1 }
                ebHolder:SetBackdropBorderColor(edge[1], edge[2], edge[3], edge[4] or 1)
            end
        end
        eb:SetScript('OnEditFocusGained', function() setHolderFocused(true) end)
        eb:SetScript('OnEditFocusLost', function() setHolderFocused(false) end)
        scroll:SetScrollChild(eb)
        -- Clicking anywhere inside the recessed box or scroll area focuses the EditBox
        -- so Ctrl+V / Shift+Insert paste into it instead of triggering WoW nameplate keybinds
        if ebHolder.EnableMouse then ebHolder:EnableMouse(true) end
        ebHolder:SetScript('OnMouseDown', function() if eb.SetFocus then eb:SetFocus() end end)
        if scroll.EnableMouse then scroll:EnableMouse(true) end
        scroll:SetScript('OnMouseDown', function() if eb.SetFocus then eb:SetFocus() end end)
        eb:SetScript('OnTextChanged', function(self)
            if box.mode == 'import' then
                local txt = self:GetText() or ''
                local lineCnt = 1
                for _ in string.gmatch(txt, '\n') do lineCnt = lineCnt + 1 end
                self:SetHeight(math.max(280, lineCnt * 16 + 20))
            end
        end)
        eb:SetScript('OnCursorChanged', function(self, _, y, _, h)
            local offset = scroll:GetVerticalScroll() or 0
            local viewH = scroll:GetHeight() or 0
            local top = -y
            local bottom = top + (h or 14)
            if top < offset then
                scroll:SetVerticalScroll(math.max(0, top))
            elseif bottom > offset + viewH then
                scroll:SetVerticalScroll(math.max(0, bottom - viewH))
            end
        end)
        box.editBox = eb
        box.scroll = scroll

        local hint = makeLabel(box, 11, false, c.mutedText)
        hint:SetPoint('BOTTOMLEFT', box, 'BOTTOMLEFT', 14, 14)
        hint:SetJustifyH('LEFT')
        box.hint = hint

        local applyBtn = makeButton(box, 'primary', { rounded = true })
        applyBtn:SetSize(134, 26)
        applyBtn:SetPoint('BOTTOMRIGHT', box, 'BOTTOMRIGHT', -14, 8)
        applyBtn:SetText(T('Імпортувати'))
        applyBtn:Hide()
        hint:SetPoint('RIGHT', applyBtn, 'LEFT', -10, 0)
        applyBtn:SetScript('OnClick', function()
            if not box.targetStatic then return end
            local rawText = box.editBox:GetText() or ''
            local ok, res1, res2, targetIdx = Statics:ImportRotationTSV(box.targetStatic, rawText)
            if ok then
                box:Hide()
                if type(box.onImported) == 'function' then
                    box.onImported(targetIdx, res1, res2)
                end
            else
                box.hint:SetTextColor(1, 0.48, 0.43)
                box.hint:SetText(T('Помилка імпорту: перевірте формат TSV (потрібен заголовок + рядки гравців).'))
            end
        end)
        box.applyBtn = applyBtn

        local function setTab(mode)
            box.mode = mode
            stylePillButton(tabDiscord, mode == 'discord')
            stylePillButton(tabTsv, mode == 'tsv')
            stylePillButton(tabImport, mode == 'import')
            box.hint:SetTextColor(c.mutedText[1], c.mutedText[2], c.mutedText[3])
            if mode == 'import' then
                box.editBox:SetHeight(280)
                box.editBox:SetText('')
                box.hint:SetText(T('Вставте TSV із Google Таблиць / Excel (A5:D..., Ctrl+V або Shift+Insert) і натисніть «Імпортувати».'))
                box.applyBtn:Show()
                if box.editBox.SetCursorPosition then box.editBox:SetCursorPosition(0) end
                if box.editBox.SetFocus then box.editBox:SetFocus() end
                if C_Timer and type(C_Timer.After) == 'function' then
                    C_Timer.After(0, function()
                        if box:IsShown() and box.mode == 'import' and box.editBox and box.editBox.SetFocus then
                            if box.editBox.SetCursorPosition then box.editBox:SetCursorPosition(0) end
                            box.editBox:SetFocus()
                        end
                    end)
                end
            else
                box.applyBtn:Hide()
                local content = mode == 'tsv' and (box.tsvText or '') or (box.discordText or '')
                local lineCnt = 1
                for _ in string.gmatch(content, '\n') do lineCnt = lineCnt + 1 end
                box.editBox:SetHeight(math.max(260, lineCnt * 16 + 20))
                box.editBox:SetText(content)
                if mode == 'tsv' then
                    box.hint:SetText(T('Натисніть Ctrl+C і вставте в Google Таблиці / Excel у комірку A6 (Ctrl+Shift+V).'))
                else
                    box.hint:SetText(T('Натисніть Ctrl+C, щоб скопіювати план ротації для Discord.'))
                end
                box.editBox:SetFocus()
                box.editBox:HighlightText()
            end
            if box.scroll and box.scroll.SetVerticalScroll then
                box.scroll:SetVerticalScroll(0)
            end
        end
        tabDiscord:SetScript('OnClick', function() setTab('discord') end)
        tabTsv:SetScript('OnClick', function() setTab('tsv') end)
        tabImport:SetScript('OnClick', function() setTab('import') end)
        box.setTab = setTab

        rotationExportPopup = box
    end
    rotationExportPopup.discordText = discordText or ''
    rotationExportPopup.tsvText = tsvText or ''
    rotationExportPopup.targetStatic = targetStatic
    rotationExportPopup.onImported = onImported
    rotationExportPopup:Show()
    rotationExportPopup.setTab(rotationExportPopup.mode or 'discord')
end

local function isCursorOverFrame(frame)
    if not frame or not frame.IsShown or not frame:IsShown() then return false end
    if type(MouseIsOver) == 'function' then
        local ok, over = pcall(MouseIsOver, frame)
        if ok then return over end
    end
    if type(frame.IsMouseOver) == 'function' then
        local ok, over = pcall(frame.IsMouseOver, frame)
        if ok then return over end
    end
    return false
end

local function renderRotation()
    local c = UIStyle.Colors
    local s = getActiveRotationStatic()
    if not s then
        currentView = 'browse'
        renderBrowse()
        return
    end
    local presets = Statics:EnsureDefaultRotation(s)
    if not presets or #presets == 0 then
        currentView = 'author'
        renderAuthor()
        return
    end
    if rotationPresetIdx < 1 then rotationPresetIdx = 1 end
    if rotationPresetIdx > #presets then rotationPresetIdx = #presets end
    local preset = presets[rotationPresetIdx]
    local gCount = type(preset.groups) == 'table' and #preset.groups or 4

    -- Top action bar
    local topBar = track(CreateFrame('Frame', nil, scrollChild))
    topBar:SetSize(CONTENT_W, 30)
    topBar:SetPoint('TOPLEFT', scrollChild, 'TOPLEFT', 0, -2)

    local backBtn = makeButton(topBar, nil, { rounded = true })
    backBtn:SetSize(88, 24)
    backBtn:SetPoint('LEFT', topBar, 'LEFT', 0, 0)
    backBtn:SetText('← ' .. T('Назад'))
    backBtn:SetScript('OnClick', function()
        rotationSelected = nil
        rotationAddingPreset = false
        if externalRotationTarget and externalRotationReturnPage then
            local retPage = externalRotationReturnPage
            externalRotationTarget = nil
            externalRotationReturnPage = nil
            currentView = 'browse'
            if OldKraken.UIHub and type(OldKraken.UIHub.ShowPage) == 'function' then
                OldKraken.UIHub:ShowPage(retPage)
            end
            return
        end
        currentView = selectedStaticId and 'author' or 'browse'
        refreshUI()
    end)

    local titleLbl = makeLabel(topBar, 15, true, c.brandGold)
    titleLbl:SetPoint('LEFT', backBtn, 'RIGHT', 10, 0)
    titleLbl:SetText(string.format('%s · %s', tostring(s.name or ''), T('Ротація')))

    local exportBtn = makeButton(topBar, 'primary', { rounded = true })
    exportBtn:SetSize(140, 24)
    exportBtn:SetPoint('RIGHT', topBar, 'RIGHT', 0, 0)
    exportBtn:SetText(T('Експорт / Імпорт'))
    exportBtn:SetScript('OnClick', function()
        showRotationExportPopup(
            Statics:FormatRotationDiscord(s, rotationPresetIdx),
            Statics:FormatRotationTSV(s, rotationPresetIdx, false),
            s,
            function(targetIdx)
                rotationPresetIdx = targetIdx or 1
                rotationSelected = nil
                refreshUI()
            end
        )
    end)

    -- Preset selector sub-bar
    local presetBar = track(UIStyle.PanelFrame(scrollChild, 'panelEdge'))
    presetBar:SetSize(CONTENT_W, 38)
    presetBar:SetPoint('TOPLEFT', scrollChild, 'TOPLEFT', 0, -38)

    local openMenus = {}
    if not rotationAddingPreset then
        local pLbl = makeLabel(presetBar, 12, false, c.mutedText)
        pLbl:SetPoint('LEFT', presetBar, 'LEFT', 10, 0)
        pLbl:SetText(T('Пресет:'))

        local prevBtn = makeButton(presetBar, nil, { rounded = true })
        prevBtn:SetSize(24, 24)
        prevBtn:SetPoint('LEFT', pLbl, 'RIGHT', 8, 0)
        prevBtn:SetText('<')
        setBtnEnabled(prevBtn, rotationPresetIdx > 1)
        prevBtn:SetScript('OnClick', function()
            if rotationPresetIdx > 1 then
                rotationPresetIdx = rotationPresetIdx - 1
                rotationSelected = nil
                refreshUI()
            end
        end)

        local dropItems = {}
        for i = 1, #presets do
            dropItems[#dropItems + 1] = { value = i, label = string.format('%d. %s', i, tostring(presets[i].name or '')) }
        end
        local dropBtn = makeSelectButton(presetBar, 176, 24)
        dropBtn:SetPoint('LEFT', prevBtn, 'RIGHT', 4, 0)
        local dropLbl = makeLabel(dropBtn, 12, false, c.text)
        dropLbl:SetPoint('LEFT', dropBtn, 'LEFT', 8, 0)
        dropLbl:SetPoint('RIGHT', dropBtn, 'RIGHT', -20, 0)
        dropLbl:SetJustifyH('LEFT')
        dropLbl:SetText(string.format('%d. %s', rotationPresetIdx, tostring(preset.name or '')))

        local menu = buildFlatMenu(scrollChild, dropBtn, 224, dropItems, function()
            return rotationPresetIdx
        end, function(val)
            rotationPresetIdx = val
            rotationSelected = nil
            refreshUI()
        end, 1, openMenus)
        openMenus[#openMenus + 1] = menu
        dropBtn:SetScript('OnClick', function()
            if menu:IsShown() then menu:Hide() else menu:Show() end
        end)

        local nextBtn = makeButton(presetBar, nil, { rounded = true })
        nextBtn:SetSize(24, 24)
        nextBtn:SetPoint('LEFT', dropBtn, 'RIGHT', 4, 0)
        nextBtn:SetText('>')
        setBtnEnabled(nextBtn, rotationPresetIdx < #presets)
        nextBtn:SetScript('OnClick', function()
            if rotationPresetIdx < #presets then
                rotationPresetIdx = rotationPresetIdx + 1
                rotationSelected = nil
                refreshUI()
            end
        end)

        local addBtn = makeButton(presetBar, nil, { rounded = true })
        addBtn:SetSize(76, 24)
        addBtn:SetPoint('LEFT', nextBtn, 'RIGHT', 6, 0)
        addBtn:SetText(T('+ Пресет'))
        addBtn:SetScript('OnClick', function()
            rotationAddingPreset = true
            refreshUI()
        end)

        local delBtn = makeButton(presetBar, 'danger', { rounded = true })
        delBtn:SetSize(76, 24)
        delBtn:SetPoint('LEFT', addBtn, 'RIGHT', 4, 0)
        delBtn:SetText(T('- Пресет'))
        setBtnEnabled(delBtn, #presets > 1)
        delBtn:SetScript('OnClick', function()
            if Statics:DeleteRotationPreset(s, rotationPresetIdx) then
                if rotationPresetIdx > #presets then rotationPresetIdx = #presets end
                rotationSelected = nil
                refreshUI()
            end
        end)

        local applyBtn = makeButton(presetBar, 'primary', { rounded = true })
        applyBtn:SetSize(102, 24)
        applyBtn:SetPoint('LEFT', delBtn, 'RIGHT', 8, 0)
        applyBtn:SetText(T('Застосувати'))
        local canApply, applyReason = false, 'no_api'
        if type(Statics.CanApplyRotation) == 'function' then
            canApply, applyReason = Statics:CanApplyRotation()
        end
        setBtnEnabled(applyBtn, canApply)
        if applyBtn.SetMotionScriptsWhileDisabled then applyBtn:SetMotionScriptsWhileDisabled(true) end
        local APPLY_REASON_TEXT = {
            not_in_raid = T('Доступно лише у рейді.'),
            no_permission = T('Потрібні права лідера або помічника рейду.'),
            combat = T('Недоступно під час бою.'),
            no_api = T('API перестановки рейду недоступний.'),
        }
        applyBtn:SetScript('OnEnter', function(self)
            if not GameTooltip then return end
            GameTooltip:SetOwner(self, 'ANCHOR_TOP')
            GameTooltip:SetText(T('Застосувати пресет у рейд'))
            if canApply then
                GameTooltip:AddLine(T('Переставить учасників поточного рейду згідно з обраним пресетом (гравці в запасі не виганяються).'), 0.78, 0.84, 0.92, true)
            else
                GameTooltip:AddLine(APPLY_REASON_TEXT[applyReason] or T('Недоступно зараз.'), 1.0, 0.48, 0.43, true)
            end
            GameTooltip:Show()
            if OldKraken.UIStyle and type(OldKraken.UIStyle.ApplyTooltipFont) == 'function' then OldKraken.UIStyle.ApplyTooltipFont(GameTooltip) end
        end)
        applyBtn:SetScript('OnLeave', function() if GameTooltip then GameTooltip:Hide() end end)
        applyBtn:SetScript('OnClick', function()
            local ok, info = Statics:ApplyRotationPreset(s, rotationPresetIdx, function(doneReason, job)
                if not OldKraken or type(OldKraken.Print) ~= 'function' then return end
                local missCount = (job and job.missing and #job.missing) or 0
                local missSuffix = missCount > 0 and string.format(T(' (не в рейді: %d)'), missCount) or ''
                if doneReason == 'done' then
                    OldKraken:Print(string.format(T('Ротацію «%s» застосовано (%d змін)%s.'), tostring(job.presetName or ''), job.movesDone or 0, missSuffix))
                elseif doneReason == 'combat' then
                    OldKraken:Print(T('|cffff5555Перестановку зупинено через початок бою.|r'))
                elseif doneReason == 'no_permission' or doneReason == 'not_in_raid' then
                    OldKraken:Print(T('|cffff5555Перестановку зупинено: перевірте рейд і права.|r'))
                elseif doneReason == 'limit' or doneReason == 'timeout' or doneReason == 'api_error' then
                    OldKraken:Print(string.format(T('|cffffc36bПерестановку завершено частково (%d змін, %s).|r'), job.movesDone or 0, tostring(doneReason)))
                end
            end)
            if not ok then
                if OldKraken and type(OldKraken.Print) == 'function' then
                    OldKraken:Print('|cffff5555' .. (APPLY_REASON_TEXT[info] or T('Не вдалося застосувати пресет.')) .. '|r')
                end
            elseif type(info) == 'table' and info.alreadyAligned then
                if OldKraken and type(OldKraken.Print) == 'function' then
                    local missCount = (info.missing and #info.missing) or 0
                    local missSuffix = missCount > 0 and string.format(T(' (не в рейді: %d)'), missCount) or ''
                    OldKraken:Print(string.format(T('Рейд уже відповідає пресету «%s»%s.'), tostring(info.presetName or ''), missSuffix))
                end
            end
        end)

        local syncRaidBtn = makeButton(presetBar, nil, { rounded = true })
        syncRaidBtn:SetSize(92, 24)
        syncRaidBtn:SetPoint('LEFT', applyBtn, 'RIGHT', 6, 0)
        syncRaidBtn:SetText(T('+ Із рейду'))
        local canSyncRaid = type(IsInRaid) == 'function' and IsInRaid() and type(GetRaidRosterInfo) == 'function'
        setBtnEnabled(syncRaidBtn, canSyncRaid)
        if syncRaidBtn.SetMotionScriptsWhileDisabled then syncRaidBtn:SetMotionScriptsWhileDisabled(true) end
        syncRaidBtn:SetScript('OnEnter', function(self)
            if not GameTooltip then return end
            GameTooltip:SetOwner(self, 'ANCHOR_TOP')
            GameTooltip:SetText(T('Додати учасників із рейду'))
            if canSyncRaid then
                GameTooltip:AddLine(T('Підтягне лише нових гравців із поточного рейду (без дублікатів) у їхні групи або в запас. Постійний склад статика не змінюється.'), 0.78, 0.84, 0.92, true)
            else
                GameTooltip:AddLine(T('Доступно лише у рейді.'), 1.0, 0.48, 0.43, true)
            end
            GameTooltip:Show()
            if OldKraken.UIStyle and type(OldKraken.UIStyle.ApplyTooltipFont) == 'function' then OldKraken.UIStyle.ApplyTooltipFont(GameTooltip) end
        end)
        syncRaidBtn:SetScript('OnLeave', function() if GameTooltip then GameTooltip:Hide() end end)
        syncRaidBtn:SetScript('OnClick', function()
            local ok, info = Statics:SyncRotationFromRaid(s, rotationPresetIdx)
            if not ok then
                if OldKraken and type(OldKraken.Print) == 'function' then
                    OldKraken:Print('|cffff5555' .. (APPLY_REASON_TEXT[info] or T('Не вдалося зчитати склад рейду.')) .. '|r')
                end
                return
            end
            if OldKraken and type(OldKraken.Print) == 'function' then
                if info.added > 0 then
                    OldKraken:Print(string.format(T('Додано з рейду: %d (уже в пресеті: %d).'), info.added, info.skipped))
                else
                    OldKraken:Print(T('Усі учасники рейду вже є в пресеті.'))
                end
            end
            rotationSelected = nil
            refreshUI()
        end)

        local infoLbl = makeLabel(presetBar, 11, false, c.mutedText)
        infoLbl:SetPoint('RIGHT', presetBar, 'RIGHT', -10, 0)
        local counts = Statics:GetRotationRoleCounts(s, rotationPresetIdx)
        local function roleHex(key)
            local col = ROLE_COLORS[key] or c.mutedText
            return string.format('%02x%02x%02x', math.floor(col[1] * 255), math.floor(col[2] * 255), math.floor(col[3] * 255))
        end
        local countsText = string.format(
            '|cff%sT:|r|cffffffff%d|r  |cff%sH:|r|cffffffff%d|r  |cff%sD:|r|cffffffff%d|r',
            roleHex('T'), counts.T,
            roleHex('H'), counts.H,
            roleHex('D'), counts.D
        )
        local rightText = string.format('%d/%d · %s', rotationPresetIdx, #presets, countsText)
        infoLbl:SetText(rightText)
    else
        local nLbl = makeLabel(presetBar, 12, true, c.brandGold)
        nLbl:SetPoint('LEFT', presetBar, 'LEFT', 10, 0)
        nLbl:SetText(T('Новий пресет:'))

        local ebHolder = CreateFrame('Frame', nil, presetBar)
        ebHolder:SetSize(240, 24)
        ebHolder:SetPoint('LEFT', nLbl, 'RIGHT', 8, 0)
        local ebBg = ebHolder:CreateTexture(nil, 'BACKGROUND')
        ebBg:SetAllPoints(ebHolder)
        if ebBg.SetColorTexture then ebBg:SetColorTexture(0.022, 0.028, 0.042, 0.98) else ebBg:SetTexture(0.022, 0.028, 0.042, 0.98) end
        local function addInputEdge(p1, p2, wEdge, hEdge)
            local tex = ebHolder:CreateTexture(nil, 'BORDER')
            tex:SetPoint(p1, ebHolder, p1, 0, 0)
            tex:SetPoint(p2, ebHolder, p2, 0, 0)
            if wEdge then tex:SetWidth(wEdge) end
            if hEdge then tex:SetHeight(hEdge) end
            if tex.SetColorTexture then tex:SetColorTexture(0.478, 0.541, 0.980, 1) else tex:SetTexture(0.478, 0.541, 0.980, 1) end
        end
        addInputEdge('TOPLEFT', 'TOPRIGHT', nil, 1)
        addInputEdge('BOTTOMLEFT', 'BOTTOMRIGHT', nil, 1)
        addInputEdge('TOPLEFT', 'BOTTOMLEFT', 1, nil)
        addInputEdge('TOPRIGHT', 'BOTTOMRIGHT', 1, nil)

        local eb = CreateFrame('EditBox', nil, ebHolder)
        eb:SetPoint('TOPLEFT', ebHolder, 'TOPLEFT', 7, 0)
        eb:SetPoint('BOTTOMRIGHT', ebHolder, 'BOTTOMRIGHT', -7, 0)
        eb:SetAutoFocus(true)
        eb:SetMaxLetters(40)
        if UIStyle.Font then UIStyle.Font(eb, 12, false) end
        eb:SetTextColor(c.text[1], c.text[2], c.text[3])

        local placeholder = makeLabel(ebHolder, 12, false, { c.mutedText[1], c.mutedText[2], c.mutedText[3], 0.65 })
        placeholder:SetPoint('LEFT', ebHolder, 'LEFT', 7, 0)
        placeholder:SetText(T('Назва пресета...'))
        eb:SetScript('OnTextChanged', function(self)
            local txt = self:GetText() or ''
            if placeholder then
                if txt == '' then placeholder:Show() else placeholder:Hide() end
            end
        end)

        if eb.SetFocus then eb:SetFocus() end
        if C_Timer and type(C_Timer.After) == 'function' then
            C_Timer.After(0, function()
                if eb and eb.IsShown and eb:IsShown() and eb.SetFocus then
                    eb:SetFocus()
                end
            end)
        end

        local function commitAdd()
            local name = eb:GetText() or ''
            local _, newIdx = Statics:AddRotationPreset(s, name, rotationPresetIdx)
            if newIdx then
                rotationPresetIdx = newIdx
                rotationAddingPreset = false
                rotationSelected = nil
                refreshUI()
            end
        end
        eb:SetScript('OnEnterPressed', commitAdd)
        eb:SetScript('OnEscapePressed', function()
            rotationAddingPreset = false
            refreshUI()
        end)

        local okBtn = makeButton(presetBar, 'primary', { rounded = true })
        okBtn:SetSize(64, 24)
        okBtn:SetPoint('LEFT', ebHolder, 'RIGHT', 8, 0)
        okBtn:SetText('OK')
        okBtn:SetScript('OnClick', commitAdd)

        local cancelBtn = makeButton(presetBar, nil, { rounded = true })
        cancelBtn:SetSize(88, 24)
        cancelBtn:SetPoint('LEFT', okBtn, 'RIGHT', 6, 0)
        cancelBtn:SetText(T('Скасувати'))
        cancelBtn:SetScript('OnClick', function()
            rotationAddingPreset = false
            refreshUI()
        end)
    end

    -- Status line
    local statusBar = track(CreateFrame('Frame', nil, scrollChild))
    statusBar:SetSize(CONTENT_W, 20)
    statusBar:SetPoint('TOPLEFT', scrollChild, 'TOPLEFT', 0, -82)
    local statusLbl = makeLabel(statusBar, 11, false, c.mutedText)
    statusLbl:SetPoint('LEFT', statusBar, 'LEFT', 2, 0)
    if rotationSelected then
        local srcName = ''
        if rotationSelected.zone == 'bench' then
            srcName = preset.bench[rotationSelected.i] or ''
        elseif preset.groups[rotationSelected.g] then
            srcName = preset.groups[rotationSelected.g][rotationSelected.i] or ''
        end
        statusLbl:SetText(string.format(T('Обрано: %s — клікни інший слот або перетягни.'), srcName))
    else
        statusLbl:SetText(T('Перетягуй гравців, клікни два слоти для обміну, ПКМ — змінити роль.'))
    end

    -- Drop targets collected during build for drag-and-drop hit testing
    local slotTargets = {}
    local zoneTargets = {}

    local function openRotationRoleMenu(btn, playerName, info)
        local sameTarget = rotationRoleMenu and rotationRoleMenu:IsShown() and rotationRoleMenu._playerName == playerName
        closeRotationRoleMenu()
        if sameTarget then return end
        local allowed = type(Statics.GetAllowedRotationRoles) == 'function'
            and Statics:GetAllowedRotationRoles(s, playerName)
            or { 'T', 'H', 'D' }
        local isOverridden = info and info.isRoleOverridden == true or false
        if #allowed <= 1 and not isOverridden then return end
        local items = {}
        for i = 1, #allowed do
            local r = allowed[i]
            items[#items + 1] = { value = r, label = ROLE_LABELS[r] or r }
        end
        if isOverridden then
            items[#items + 1] = { value = '__reset__', label = 'Скинути роль' }
        end
        if GameTooltip then GameTooltip:Hide() end
        local c = UIStyle.Colors
        local curRole = info and info.role or nil
        local menu = ensureRotationRoleMenu(UIParent or pageFrame)
        local rowH = 22
        menu:SetSize(132, #items * rowH + 8)
        menu:ClearAllPoints()
        menu:SetPoint('TOPLEFT', btn, 'BOTTOMLEFT', 0, -2)
        for i = 1, #menu._rows do
            local row = menu._rows[i]
            local it = items[i]
            if it then
                row._val = it.value
                row.lbl:SetText(T(it.label))
                local active = (it.value == curRole)
                if active then row.activeBg:Show() else row.activeBg:Hide() end
                local col = active and c.brandGold or c.text
                row.lbl:SetTextColor(col[1], col[2], col[3])
                row:Show()
            else
                row._val = nil
                row:Hide()
            end
        end
        menu._onSelect = function(val)
            if val == '__reset__' then
                Statics:SetRotationRoleOverride(s, rotationPresetIdx, playerName, nil)
            else
                Statics:SetRotationRoleOverride(s, rotationPresetIdx, playerName, val)
            end
            refreshUI()
        end
        menu._playerName = playerName
        menu:Show()
        if menu.Raise then menu:Raise() end
    end

    local function attachSlotBehavior(btn, playerName, zone, gIdx, sIdx, info)
        if btn.RegisterForClicks then btn:RegisterForClicks('LeftButtonUp', 'RightButtonUp') end
        btn:SetScript('OnClick', function(_, mouseButton)
            if rotationDragState then return end
            if mouseButton == 'RightButton' then
                openRotationRoleMenu(btn, playerName, info)
                return
            end
            closeRotationRoleMenu()
            if not rotationSelected then
                rotationSelected = { zone = zone, g = gIdx, i = sIdx }
                refreshUI()
                return
            end
            if rotationSelected.zone == zone and rotationSelected.g == gIdx and rotationSelected.i == sIdx then
                rotationSelected = nil
                refreshUI()
                return
            end
            Statics:SwapRotationSlots(s, rotationPresetIdx, rotationSelected.zone, rotationSelected.g, rotationSelected.i, zone, gIdx, sIdx)
            rotationSelected = nil
            refreshUI()
        end)

        btn:RegisterForDrag('LeftButton')
        btn:SetScript('OnDragStart', function()
            closeRotationRoleMenu()
            rotationDragState = { zone = zone, g = gIdx, i = sIdx, name = playerName }
            rotationSelected = nil
            local ghost = ensureRotationGhost()
            local gInfo = Statics:GetRotationMemberInfo(s, playerName)
            ghost.label:SetText(coloredName(playerName, gInfo and gInfo.classFile))
            ghost:Show()
            statusLbl:SetText(string.format(T('Перетягування: %s'), playerName))
            ghost:SetScript('OnUpdate', function(self)
                local cx, cy = GetCursorPosition()
                local scale = UIParent and UIParent.GetEffectiveScale and UIParent:GetEffectiveScale() or 1
                self:ClearAllPoints()
                self:SetPoint('CENTER', UIParent, 'BOTTOMLEFT', cx / scale, cy / scale)
            end)
        end)
        btn:SetScript('OnDragStop', function()
            local src = rotationDragState
            stopRotationDrag()
            if not src then return end
            for _, t in ipairs(slotTargets) do
                if isCursorOverFrame(t.frame) then
                    if Statics:SwapRotationSlots(s, rotationPresetIdx, src.zone, src.g, src.i, t.zone, t.g, t.i) then
                        refreshUI()
                        return
                    end
                end
            end
            for _, zt in ipairs(zoneTargets) do
                if isCursorOverFrame(zt.frame) then
                    if Statics:MoveRotationEntry(s, rotationPresetIdx, src.zone, src.g, src.i, zt.zone, zt.g) then
                        refreshUI()
                        return
                    end
                end
            end
            refreshUI()
        end)
    end

    local function createSlotRow(parent, playerName, zone, gIdx, sIdx, w, x, y)
        local isSel = rotationSelected and rotationSelected.zone == zone and rotationSelected.g == gIdx and rotationSelected.i == sIdx
        local btn = CreateFrame('Button', nil, parent)
        btn:SetSize(w, 26)
        btn:SetPoint('TOPLEFT', parent, 'TOPLEFT', x, y)
        local bg = btn:CreateTexture(nil, 'BACKGROUND')
        bg:SetAllPoints(btn)
        local bgR, bgG, bgB, bgA
        if isSel then
            bgR, bgG, bgB, bgA = 0.102, 0.141, 0.302, 1
        elseif (sIdx % 2) == 1 then
            bgR, bgG, bgB, bgA = 0.085, 0.110, 0.155, 0.96
        else
            bgR, bgG, bgB, bgA = 0.048, 0.064, 0.092, 0.92
        end
        if bg.SetColorTexture then bg:SetColorTexture(bgR, bgG, bgB, bgA) else bg:SetTexture(bgR, bgG, bgB, bgA) end

        -- Crisp 1px row hairline border (matches UIStyle palette)
        local edgeR, edgeG, edgeB, edgeA
        if isSel then
            edgeR, edgeG, edgeB, edgeA = 0.478, 0.541, 0.980, 1
        else
            edgeR, edgeG, edgeB, edgeA = 0.22, 0.26, 0.34, 0.85
        end
        local function addEdge(p1, p2, wEdge, hEdge)
            local tex = btn:CreateTexture(nil, 'BORDER')
            tex:SetPoint(p1, btn, p1, 0, 0)
            tex:SetPoint(p2, btn, p2, 0, 0)
            if wEdge then tex:SetWidth(wEdge) end
            if hEdge then tex:SetHeight(hEdge) end
            if tex.SetColorTexture then tex:SetColorTexture(edgeR, edgeG, edgeB, edgeA) else tex:SetTexture(edgeR, edgeG, edgeB, edgeA) end
        end
        addEdge('TOPLEFT', 'TOPRIGHT', nil, 1)
        addEdge('BOTTOMLEFT', 'BOTTOMRIGHT', nil, 1)
        addEdge('TOPLEFT', 'BOTTOMLEFT', 1, nil)
        addEdge('TOPRIGHT', 'BOTTOMRIGHT', 1, nil)

        local info = Statics:GetRotationMemberInfo(s, playerName, rotationPresetIdx)
        local roleKey = info and info.role or nil
        local rc = (roleKey and ROLE_COLORS[roleKey]) or c.mutedText
        local roleTexIdx = roleKey == 'T' and 0 or roleKey == 'H' and 1 or roleKey == 'D' and 2 or nil
        local roleAnchor
        if roleTexIdx ~= nil then
            local icon = btn:CreateTexture(nil, 'ARTWORK')
            icon:SetSize(15, 15)
            icon:SetPoint('LEFT', btn, 'LEFT', 6, 0)
            icon:SetTexture('Interface\\AddOns\\' .. (OldKraken.name or 'OldKraken') .. '\\Media\\RoleIcons.tga')
            icon:SetTexCoord(roleTexIdx / 4, (roleTexIdx + 1) / 4, 0, 1)
            icon:SetVertexColor(rc[1], rc[2], rc[3], 1)
            roleAnchor = icon
        else
            local dot = makeLabel(btn, 12, true, c.brandGold)
            dot:SetPoint('LEFT', btn, 'LEFT', 9, 0)
            dot:SetText('?')
            roleAnchor = dot
        end

        local benchCnt, totalCnt = Statics:CountPlayerBenchPresets(s, playerName)
        local bLbl = makeLabel(btn, 10, false, isSel and { 1, 1, 1 } or c.mutedText)
        bLbl:SetPoint('RIGHT', btn, 'RIGHT', -6, 0)
        bLbl:SetText(string.format(T('Б:%d/%d'), benchCnt, totalCnt))

        local nameLbl = makeLabel(btn, 11, isSel, isSel and { 1, 1, 1 } or c.text)
        nameLbl:SetPoint('LEFT', roleAnchor, 'RIGHT', 6, 0)
        nameLbl:SetPoint('RIGHT', bLbl, 'LEFT', -4, 0)
        nameLbl:SetJustifyH('LEFT')
        nameLbl:SetText(isSel and playerName or coloredName(playerName, info and info.classFile))

        local isRoleOverridden = info and info.isRoleOverridden == true or false
        local allowedRoles = type(Statics.GetAllowedRotationRoles) == 'function'
            and Statics:GetAllowedRotationRoles(s, playerName) or nil
        local canCycleRole = not allowedRoles or #allowedRoles > 1
        if canCycleRole or isRoleOverridden then
            btn:SetScript('OnEnter', function(self)
                if not GameTooltip then return end
                GameTooltip:SetOwner(self, 'ANCHOR_TOP')
                GameTooltip:SetText(coloredName(playerName, info and info.classFile))
                if canCycleRole then
                    GameTooltip:AddLine(T('ПКМ — змінити роль (Танк / Лікар / DPS).'), 0.78, 0.84, 0.92, true)
                end
                if isRoleOverridden then
                    GameTooltip:AddLine(T('Роль перевизначена лише для цього пресета.'), c.brandGold[1], c.brandGold[2], c.brandGold[3], true)
                end
                GameTooltip:Show()
            if OldKraken.UIStyle and type(OldKraken.UIStyle.ApplyTooltipFont) == 'function' then OldKraken.UIStyle.ApplyTooltipFont(GameTooltip) end
            end)
            btn:SetScript('OnLeave', function() if GameTooltip then GameTooltip:Hide() end end)
        end

        attachSlotBehavior(btn, playerName, zone, gIdx, sIdx, info)
        slotTargets[#slotTargets + 1] = { frame = btn, zone = zone, g = gIdx, i = sIdx }
        return btn
    end

    -- Main grid geometry: left 608px (2 cols x N rows) | gap 16px | right 260px (Bench)
    local GRID_TOP = -108
    local LEFT_W = 608
    local GRP_GAP = 12
    local GRP_W = math.floor((LEFT_W - GRP_GAP) / 2)
    local GRP_H = 166
    local BENCH_W = CONTENT_W - LEFT_W - 16
    local rows = math.ceil(gCount / 2)

    for g = 1, gCount do
        local col = (g - 1) % 2
        local row = math.floor((g - 1) / 2)
        local gx = col * (GRP_W + GRP_GAP)
        local gy = GRID_TOP - row * (GRP_H + GRP_GAP)

        local grpPanel = track(UIStyle.PanelFrame(scrollChild, 'panelEdge'))
        grpPanel:SetSize(GRP_W, GRP_H)
        grpPanel:SetPoint('TOPLEFT', scrollChild, 'TOPLEFT', gx, gy)
        zoneTargets[#zoneTargets + 1] = { frame = grpPanel, zone = 'group', g = g }

        local grpHdr = makeLabel(grpPanel, 12, true, c.brandGold)
        grpHdr:SetPoint('TOPLEFT', grpPanel, 'TOPLEFT', 10, -7)
        grpHdr:SetText(string.format('%s %d', T('Група'), g))

        local grp = preset.groups[g] or {}
        local grpCnt = makeLabel(grpPanel, 11, false, c.mutedText)
        grpCnt:SetPoint('TOPRIGHT', grpPanel, 'TOPRIGHT', -10, -8)
        grpCnt:SetText(string.format('%d/5', #grp))

        for i = 1, #grp do
            createSlotRow(grpPanel, grp[i], 'group', g, i, GRP_W - 16, 8, -26 - (i - 1) * 28)
        end
    end

    -- Right panel: Лава запасних (Bench)
    local leftTotalH = rows * GRP_H + (rows - 1) * GRP_GAP
    local benchItems = preset.bench or {}
    local benchH = math.max(leftTotalH, 42 + #benchItems * 28 + 12)
    local benchPanel = track(UIStyle.PanelFrame(scrollChild, 'panelEdge'))
    benchPanel:SetSize(BENCH_W, benchH)
    benchPanel:SetPoint('TOPLEFT', scrollChild, 'TOPLEFT', LEFT_W + 16, GRID_TOP)
    zoneTargets[#zoneTargets + 1] = { frame = benchPanel, zone = 'bench', g = -1 }

    local benchHdr = makeLabel(benchPanel, 12, true, c.brandGold)
    benchHdr:SetPoint('TOPLEFT', benchPanel, 'TOPLEFT', 10, -7)
    benchHdr:SetText(T('Лава запасних'))

    local benchCntLbl = makeLabel(benchPanel, 11, false, c.mutedText)
    benchCntLbl:SetPoint('TOPRIGHT', benchPanel, 'TOPRIGHT', -10, -8)
    benchCntLbl:SetText(tostring(#benchItems))

    for i = 1, #benchItems do
        createSlotRow(benchPanel, benchItems[i], 'bench', -1, i, BENCH_W - 16, 8, -26 - (i - 1) * 28)
    end

    -- Bottom compact Discord preview
    local previewY = GRID_TOP - math.max(leftTotalH, benchH) - 12
    local previewPanel = track(UIStyle.PanelFrame(scrollChild, 'panelEdge'))
    local previewText = Statics:FormatRotationDiscord(s, rotationPresetIdx)
    local previewLines = 1
    for _ in string.gmatch(previewText, '\n') do previewLines = previewLines + 1 end
    local previewH = math.max(66, 28 + previewLines * 14)
    previewPanel:SetSize(CONTENT_W, previewH)
    previewPanel:SetPoint('TOPLEFT', scrollChild, 'TOPLEFT', 0, previewY)

    local previewLblHdr = makeLabel(previewPanel, 11, true, c.mutedText)
    previewLblHdr:SetPoint('TOPLEFT', previewPanel, 'TOPLEFT', 10, -8)
    previewLblHdr:SetText(T('Попередній перегляд експорту (Discord)'))

    local previewBody = makeLabel(previewPanel, 11, false, c.text)
    previewBody:SetPoint('TOPLEFT', previewPanel, 'TOPLEFT', 10, -28)
    previewBody:SetWidth(CONTENT_W - 20)
    previewBody:SetJustifyH('LEFT')
    previewBody:SetJustifyV('TOP')
    if previewBody.SetSpacing then previewBody:SetSpacing(4) end
    if previewBody.SetWordWrap then previewBody:SetWordWrap(true) end
    previewBody:SetText(previewText)

    local wrappedH = (previewBody.GetStringHeight and previewBody:GetStringHeight()) or 0
    previewH = math.max(previewH, math.ceil(wrappedH) + 38)
    previewPanel:SetSize(CONTENT_W, previewH)

    scrollChild:SetHeight(math.abs(previewY) + previewH + 20)
end

refreshUI = function()
    if not pageFrame or not scrollChild then return end
    clearDynamic()
    if listScroll then
        local hasPinnedFilter = (currentView == 'browse' or currentView == 'freeAgents')
        local offset = hasPinnedFilter and ((baseTopOffset or 47) + 56) or (baseTopOffset or 47)
        listScroll:ClearAllPoints()
        listScroll:SetPoint('TOPLEFT', pageFrame, 'TOPLEFT', 0, -offset)
        listScroll:SetPoint('BOTTOMRIGHT', pageFrame, 'BOTTOMRIGHT', -22, 0)
        local currentTargetKey = (currentView == 'rotation' and externalRotationTarget and externalRotationTarget.id) or selectedStaticId
        if currentView ~= lastRenderedView or currentTargetKey ~= lastRenderedStaticId then
            if type(listScroll.SetVerticalScroll) == 'function' then
                listScroll:SetVerticalScroll(0)
            end
            lastRenderedView = currentView
            lastRenderedStaticId = currentTargetKey
        end
    end
    if modeTabBrowse and modeTabAgents then
        local isFa = (currentView == 'freeAgents' or currentView == 'freeAgentAuthor')
        stylePillButton(modeTabBrowse, not isFa)
        stylePillButton(modeTabAgents, isFa)
        local faList = type(Statics.GetFreeAgents) == 'function' and Statics:GetFreeAgents() or {}
        modeTabAgents:SetText(string.format(T('Вільні агенти (%d)'), #faList))
    end
    if currentView == 'author' then
        renderAuthor()
    elseif currentView == 'details' then
        renderDetails()
    elseif currentView == 'rotation' then
        renderRotation()
    elseif currentView == 'freeAgents' then
        renderFreeAgents()
    else
        renderBrowse()
    end
end

local refreshedInOnShow = false

function Statics:ShowFreeAgents()
    externalRotationTarget = nil
    externalRotationReturnPage = nil
    currentView = 'freeAgents'
    refreshedInOnShow = false
    if OldKraken.UIHub and type(OldKraken.UIHub.ShowPage) == 'function' then
        OldKraken.UIHub:ShowPage('statics')
    end
    if pageFrame and not refreshedInOnShow then refreshUI() end
end

function Statics:OpenRotationForTarget(target, returnPage)
    if type(target) ~= 'table' then return false end
    externalRotationTarget = target
    externalRotationReturnPage = type(returnPage) == 'string' and returnPage ~= '' and returnPage or nil
    rotationPresetIdx = 1
    rotationSelected = nil
    rotationAddingPreset = false
    currentView = 'rotation'
    refreshedInOnShow = false
    if OldKraken.UIHub and type(OldKraken.UIHub.ShowPage) == 'function' then
        OldKraken.UIHub:ShowPage('statics')
    end
    if pageFrame and not refreshedInOnShow then refreshUI() end
    return true
end

local lastRotationSource = nil

function Statics:SetLastRotationSource(kind, id)
    if (kind ~= 'static' and kind ~= 'event') or type(id) ~= 'string' or id == '' then return end
    lastRotationSource = { kind = kind, id = id }
    if OldKraken and type(OldKraken.DB) == 'table' and type(OldKraken.DB.statics) == 'table' then
        OldKraken.DB.statics._lastRotation = { kind = kind, id = id }
    end
end

function Statics:GetLastRotationSource()
    if type(lastRotationSource) == 'table' and lastRotationSource.kind and lastRotationSource.id then
        return lastRotationSource
    end
    if OldKraken and type(OldKraken.DB) == 'table' and type(OldKraken.DB.statics) == 'table' then
        local saved = OldKraken.DB.statics._lastRotation
        if type(saved) == 'table' and (saved.kind == 'static' or saved.kind == 'event') and type(saved.id) == 'string' and saved.id ~= '' then
            lastRotationSource = { kind = saved.kind, id = saved.id }
            return lastRotationSource
        end
    end
    return nil
end

local function findOwnedStaticIdForRotation(self)
    local me = self:GetPlayerIdentity()
    if selectedStaticId and self:GetStatic(selectedStaticId) then
        local sel = self:GetStatic(selectedStaticId)
        if sel and sel.rl == me then return selectedStaticId end
    end
    for _, item in ipairs(self:ListStatics()) do
        if item and item.rl == me then
            return item.id
        end
    end
    return nil
end

function Statics:OpenSmartRotation(mode)
    if mode == 'event' then
        local ev = OldKraken and OldKraken.GuildEvents
        local key = ev and type(ev.GetNearestOwnedEventKey) == 'function' and ev:GetNearestOwnedEventKey() or nil
        if key and ev:OpenRotation(key) then return true end
        if OldKraken and type(OldKraken.Print) == 'function' then
            OldKraken:Print(T('Немає активної події під вашим керівництвом для відкриття ротації.'))
        end
        return false
    end
    if mode == 'static' then
        local staticId = findOwnedStaticIdForRotation(self)
        if staticId then return self:OpenRotation(staticId) end
        if OldKraken and type(OldKraken.Print) == 'function' then
            OldKraken:Print(T('Немає статика під вашим керівництвом для відкриття ротації.'))
        end
        return false
    end
    local last = self:GetLastRotationSource()
    if last then
        if last.kind == 'event' then
            local ev = OldKraken and OldKraken.GuildEvents
            if ev and type(ev.OpenRotation) == 'function' and ev:OpenRotation(last.id) then
                return true
            end
        elseif last.kind == 'static' then
            local s = self:GetStatic(last.id)
            if s and s.rl == self:GetPlayerIdentity() then
                return self:OpenRotation(last.id)
            end
        end
    end
    local staticId = findOwnedStaticIdForRotation(self)
    if staticId then
        return self:OpenRotation(staticId)
    end
    local ev = OldKraken and OldKraken.GuildEvents
    local key = ev and type(ev.GetNearestOwnedEventKey) == 'function' and ev:GetNearestOwnedEventKey() or nil
    if key and ev:OpenRotation(key) then
        return true
    end
    if OldKraken and type(OldKraken.Print) == 'function' then
        OldKraken:Print(T('Немає статика або активної події під вашим керівництвом для відкриття ротації.'))
    end
    return false
end

function Statics:OpenRotation(staticId)
    externalRotationTarget = nil
    externalRotationReturnPage = nil
    local targetId = staticId
    if not targetId then
        targetId = findOwnedStaticIdForRotation(self)
    end
    if targetId and self:GetStatic(targetId) then
        selectedStaticId = targetId
        self:SetLastRotationSource('static', targetId)
    else
        selectedStaticId = nil
        if OldKraken and type(OldKraken.Print) == 'function' then
            OldKraken:Print(T('Немає статика під вашим керівництвом для відкриття ротації.'))
        end
        return false
    end
    rotationPresetIdx = 1
    rotationSelected = nil
    rotationAddingPreset = false
    currentView = 'rotation'
    refreshedInOnShow = false
    if OldKraken.UIHub and type(OldKraken.UIHub.ShowPage) == 'function' then
        OldKraken.UIHub:ShowPage('statics')
    end
    if pageFrame and not refreshedInOnShow then refreshUI() end
    return true
end

function Statics:OpenStaticDetails(staticId)
    if type(staticId) ~= 'string' or staticId == '' then return end
    externalRotationTarget = nil
    externalRotationReturnPage = nil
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
    baseTopOffset = topOffset

    modeTabBrowse = makeButton(pageFrame, false)
    modeTabBrowse:SetSize(134, 24)
    modeTabBrowse:SetPoint('TOPLEFT', pageFrame, 'TOPLEFT', 112, -2)
    modeTabBrowse:SetText(T('Вітрина статиків'))
    modeTabBrowse:SetScript('OnClick', function()
        currentView = 'browse'
        refreshUI()
    end)

    modeTabAgents = makeButton(pageFrame, false)
    modeTabAgents:SetSize(148, 24)
    modeTabAgents:SetPoint('LEFT', modeTabBrowse, 'RIGHT', 6, 0)
    modeTabAgents:SetText(T('Вільні агенти (0)'))
    modeTabAgents:SetScript('OnClick', function()
        currentView = 'freeAgents'
        refreshUI()
    end)

    local scroll = CreateFrame('ScrollFrame', 'OldKrakenStaticsScroll', pageFrame, 'UIPanelScrollFrameTemplate')
    listScroll = scroll
    scroll:SetPoint('TOPLEFT', pageFrame, 'TOPLEFT', 0, -topOffset)
    scroll:SetPoint('BOTTOMRIGHT', pageFrame, 'BOTTOMRIGHT', -22, 0)
    if UIStyle.ScrollBar then
        UIStyle.ScrollBar(scroll)
    end
    if scroll.EnableMouseWheel then scroll:EnableMouseWheel(true) end
    local origScrollWheel = type(scroll.GetScript) == 'function' and scroll:GetScript('OnMouseWheel')
    scroll:SetScript('OnMouseWheel', function(self, delta)
        if OldKraken.UIHub and OldKraken.UIHub.HandleScaleWheel and OldKraken.UIHub:HandleScaleWheel(delta) then return end
        if type(origScrollWheel) == 'function' then
            origScrollWheel(self, delta)
        elseif type(ScrollFrameTemplate_OnMouseWheel) == 'function' then
            ScrollFrameTemplate_OnMouseWheel(self, delta)
        end
    end)

    scrollChild = CreateFrame('Frame', nil, scroll)
    scrollChild:SetWidth(CONTENT_W)
    scrollChild:SetHeight(560)
    scroll:SetScrollChild(scrollChild)

    pageFrame:SetScript('OnShow', function()
        Statics:RequestSync(false)
        if not pageSyncTicker and C_Timer and type(C_Timer.NewTicker) == 'function' then
            pageSyncTicker = C_Timer.NewTicker(30, function()
                if pageFrame and pageFrame:IsShown() then Statics:RequestSync(false) end
            end)
        end
        if pendingDeepLinkId and Statics:GetStatic(pendingDeepLinkId) then
            selectedStaticId = pendingDeepLinkId
            currentView = 'details'
            pendingDeepLinkId = nil
        end
        refreshedInOnShow = true
        refreshUI()
    end)

    pageFrame:SetScript('OnHide', function()
        if pageSyncTicker and type(pageSyncTicker.Cancel) == 'function' then pageSyncTicker:Cancel() end
        pageSyncTicker = nil
        stopCooldownTimer()
        stopRotationDrag()
        if not pendingDeepLinkId then
            currentView = 'browse'
            selectedStaticId = nil
            showMyApps = false
        end
    end)

    if type(pageFrame.RegisterEvent) == 'function' and type(pageFrame.SetScript) == 'function' then
        pcall(pageFrame.RegisterEvent, pageFrame, 'GROUP_ROSTER_UPDATE')
        pageFrame:SetScript('OnEvent', function()
            if pageFrame and pageFrame:IsShown() then
                refreshUI()
            end
        end)
    end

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
