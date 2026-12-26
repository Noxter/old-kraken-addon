local T = OldKraken.Translate or function(text) return text end
local Hub = {pages = {}, pageOrder = {}, buttons = {}, currentPage = nil}
OldKraken.UIHub = Hub
local colors = OldKraken.UIStyle.Colors

-- Window geometry (design grid): 1140x680, 30 px header, 190 px sidebar.
-- Content area: 948x648, 24 px horizontal padding, 20 px top padding, 16 px block spacing.
local WINDOW_WIDTH, WINDOW_HEIGHT, HEADER_HEIGHT, SIDEBAR_WIDTH = 1140, 680, 30, 190
local PAD_X, PAD_TOP, SPACING = 24, 20, 16
local TITLE_HEIGHT = 31
local CONTENT_WIDTH = WINDOW_WIDTH - 2 - SIDEBAR_WIDTH
local CONTENT_HEIGHT = WINDOW_HEIGHT - HEADER_HEIGHT - 2
local PAGE_WIDTH = CONTENT_WIDTH - PAD_X * 2
local PAGE_HEIGHT = CONTENT_HEIGHT - PAD_TOP * 2
local NAV_TOP, NAV_STEP = 115, 45
Hub.geometry = {
    pageWidth = PAGE_WIDTH, pageHeight = PAGE_HEIGHT, pageTop = PAD_TOP,
    titleRowTop = PAD_TOP, titleHeight = TITLE_HEIGHT, spacing = SPACING,
}

local NAV_ACTIVE_BG = {0.102, 0.141, 0.302, 1}
local NAV_ACTIVE_EDGE = {0.478, 0.541, 0.980, 1}
local NAV_INACTIVE_BG = {0.08, 0.095, 0.125, 1}
local NAV_INACTIVE_EDGE = {0.20, 0.23, 0.29, 0.85}

local function updateButtons()
    local activeLabel = colors.white or {1, 1, 1}
    local inactiveLabel = colors.mutedText or {0.63, 0.67, 0.73}
    for key, button in pairs(Hub.buttons) do
        local selected = key == Hub.currentPage
        button.activeBar:Hide()
        local fillColor = selected and (colors.sel or NAV_ACTIVE_BG) or (colors.button or NAV_INACTIVE_BG)
        local edgeColor = selected and (colors.selEdge or NAV_ACTIVE_EDGE) or (colors.buttonEdge or NAV_INACTIVE_EDGE)
        if button.activeFillParts then
            for _, t in ipairs(button.activeFillParts) do
                t:SetVertexColor(fillColor[1], fillColor[2], fillColor[3], fillColor[4] or 1)
                t.color = fillColor
                t:SetShown(selected)
            end
            for _, t in ipairs(button.activeRingParts) do
                t:SetVertexColor(edgeColor[1], edgeColor[2], edgeColor[3], edgeColor[4] or 1)
                t.color = edgeColor
                t:SetShown(selected)
            end
        elseif button.activeFill then
            button.activeFill:SetColorTexture(fillColor[1], fillColor[2], fillColor[3], fillColor[4] or 1)
            button.activeFill:SetShown(selected)
            for _, edge in ipairs(button.activeEdges or {}) do
                edge:SetColorTexture(edgeColor[1], edgeColor[2], edgeColor[3], edgeColor[4] or 1)
                edge:SetShown(selected)
            end
        end
        local labelColor = selected and activeLabel or inactiveLabel
        local shortcutColor = selected and colors.brandGold or inactiveLabel
        button.label:SetTextColor(labelColor[1], labelColor[2], labelColor[3])
        button.shortcut:SetTextColor(shortcutColor[1], shortcutColor[2], shortcutColor[3])
        if type(button.shortcutIcon) == 'table' then
            button.shortcutIcon:SetVertexColor(shortcutColor[1], shortcutColor[2], shortcutColor[3], 1)
        end
    end
end

local function layoutNavButtons()
    if not Hub.frame then return end
    local bottomPages = {}
    for _, page in ipairs(Hub.pageOrder) do
        if page.placement == 'bottom' then
            bottomPages[#bottomPages + 1] = page
        end
    end
    local bottomTotal = #bottomPages
    for idx, page in ipairs(bottomPages) do
        local btn = Hub.buttons[page.key]
        if btn then
            if type(btn.ClearAllPoints) == 'function' then btn:ClearAllPoints() end
            btn:SetPoint('BOTTOMLEFT', Hub.frame, 'BOTTOMLEFT', 14, 18 + (bottomTotal - idx) * NAV_STEP)
        end
    end
    if bottomTotal > 0 then
        if not Hub.bottomDivider and type(Hub.frame.CreateTexture) == 'function' then
            local div = Hub.frame:CreateTexture(nil, 'ARTWORK')
            div:SetSize(164, 1)
            div:SetColorTexture(unpack(colors.panelEdge))
            Hub.bottomDivider = div
        end
        if Hub.bottomDivider then
            if type(Hub.bottomDivider.ClearAllPoints) == 'function' then Hub.bottomDivider:ClearAllPoints() end
            Hub.bottomDivider:SetPoint('BOTTOMLEFT', Hub.frame, 'BOTTOMLEFT', 14, 18 + bottomTotal * NAV_STEP + 6)
            Hub.bottomDivider:Show()
        end
    elseif Hub.bottomDivider then
        Hub.bottomDivider:Hide()
    end
    if Hub.discordButton then
        if type(Hub.discordButton.ClearAllPoints) == 'function' then Hub.discordButton:ClearAllPoints() end
        Hub.discordButton:SetPoint('BOTTOMLEFT', Hub.frame, 'BOTTOMLEFT', 14, 18 + bottomTotal * NAV_STEP + 14)
    end
end

local function createPageButton(page)
    local button = CreateFrame('Button', nil, Hub.frame, 'UIPanelButtonTemplate')
    OldKraken.UIStyle.Button(button, nil, {rounded = true})
    button:SetSize(164, 39)
    if page.placement ~= 'bottom' then
        button:SetPoint('TOPLEFT', Hub.frame, 'TOPLEFT', 14, -NAV_TOP - ((page.topIndex or page.index) - 1) * NAV_STEP)
    end
    button:SetScript('OnClick', function() Hub:ShowPage(page.key) end)

    local base = 'Interface\\AddOns\\' .. (OldKraken and OldKraken.name or 'OldKraken') .. '\\Media\\'
    local function slice(file, layer, sublayer)
        local parts = {}
        for i, range in ipairs({{0, 0.25}, {0.25, 0.75}, {0.75, 1}}) do
            local t = button:CreateTexture(nil, layer, nil, sublayer)
            t:SetTexture(base .. file)
            t:SetTexCoord(range[1], range[2], 0, 1)
            t:SetPoint('TOP', button, 'TOP', 0, 0)
            t:SetPoint('BOTTOM', button, 'BOTTOM', 0, 0)
            if i == 1 then t:SetPoint('LEFT', button, 'LEFT', 0, 0); t:SetWidth(6)
            elseif i == 3 then t:SetPoint('RIGHT', button, 'RIGHT', 0, 0); t:SetWidth(6)
            else t:SetPoint('LEFT', parts[1], 'RIGHT', 0, 0); t:SetPoint('RIGHT', button, 'RIGHT', -6, 0) end
            t:Hide()
            parts[i] = t
        end
        return parts
    end

    button.activeFillParts = slice('PillFill.tga', 'BACKGROUND', 1)
    button.activeRingParts = slice('PillRing.tga', 'BORDER', 1)
    button.activeFill = button.activeFillParts[2]
    button.activeEdges = button.activeRingParts
    button.activeBorder = button.activeEdges[1]

    button.activeBar = button:CreateTexture(nil, 'ARTWORK')
    button.activeBar:SetPoint('TOPLEFT', button, 'TOPLEFT', 1, -6)
    button.activeBar:SetSize(3, 27)
    button.activeBar:SetColorTexture(unpack(colors.brandGold))
    button.activeBar:Hide()

    button.shortcut = button:CreateFontString(nil, 'OVERLAY', 'GameFontNormalSmall')
    if OldKraken.UIStyle.Font then OldKraken.UIStyle.Font(button.shortcut, 13) end
    button.shortcut:SetPoint('LEFT', button, 'LEFT', 12, 0)
    button.shortcut:SetWidth(24)
    button.shortcut:SetText(page.shortcut)
    if page.icon then
        local icon = button:CreateTexture(nil, 'OVERLAY')
        icon:SetSize(14, 14)
        icon:SetPoint('CENTER', button.shortcut, 'CENTER', 0, 0)
        icon:SetTexture(base .. page.icon)
        button.shortcutIcon = icon
    end

    button.label = button:CreateFontString(nil, 'OVERLAY', 'GameFontNormal')
    if OldKraken.UIStyle.Font then OldKraken.UIStyle.Font(button.label, 14) end
    button.label:SetPoint('LEFT', button, 'LEFT', 38, 0)
    button.label:SetJustifyH('LEFT')
    button.label:SetText(T(page.title))

    Hub.buttons[page.key] = button
    if page.placement == 'bottom' then layoutNavButtons() end
    updateButtons()
end

function Hub:RegisterPage(key, title, shortcut, create, options)
    assert(type(key) == 'string' and key ~= '', 'UI page key must be a non-empty string')
    assert(type(title) == 'string' and title ~= '', 'UI page title must be a non-empty string')
    assert(type(create) == 'function', 'UI page factory must be a function')
    assert(not self.pages[key], 'UI page already registered: ' .. key)

    local placement = type(options) == 'table' and options.placement or 'top'
    local icon = type(options) == 'table' and options.icon or nil
    local topIndex = nil
    if placement ~= 'bottom' then
        topIndex = 0
        for _, existing in ipairs(self.pageOrder) do
            if existing.placement ~= 'bottom' then topIndex = topIndex + 1 end
        end
        topIndex = topIndex + 1
    end
    local page = {key = key, title = title, shortcut = shortcut or '', icon = icon, create = create, index = #self.pageOrder + 1, placement = placement, topIndex = topIndex}
    self.pages[key] = page
    self.pageOrder[#self.pageOrder + 1] = page
    if self.frame then createPageButton(page) end
end

local SCALE_PRESETS = {0.85, 1.0, 1.15, 1.25, 1.4}

local function savedScale()
    local s = OldKraken.DB and OldKraken.DB.settings
    local val = type(s) == 'table' and tonumber(s.uiScale)
    if val and val >= 0.75 and val <= 1.5 then return val end
    return 1.0
end

local function applyScale(value)
    local scale = tonumber(value)
    if not scale or scale < 0.75 or scale > 1.5 then scale = 1.0 end
    if OldKraken.DB and type(OldKraken.DB.settings) == 'table' then
        OldKraken.DB.settings.uiScale = scale
    end
    if Hub.frame and type(Hub.frame.SetScale) == 'function' then
        Hub.frame:SetScale(scale)
    end
    if Hub.scaleButton then
        Hub.scaleButton:SetText(math.floor(scale * 100 + 0.5) .. '%')
    end
end

function Hub:HandleScaleWheel(delta)
    if type(IsControlKeyDown) ~= 'function' or not IsControlKeyDown() then return false end
    if not delta or delta == 0 then return false end
    local current = savedScale()
    local closest, bestDist = 1, math.abs(current - SCALE_PRESETS[1])
    for i = 2, #SCALE_PRESETS do
        local dist = math.abs(current - SCALE_PRESETS[i])
        if dist < bestDist then closest, bestDist = i, dist end
    end
    local target = delta > 0 and math.min(#SCALE_PRESETS, closest + 1) or math.max(1, closest - 1)
    applyScale(SCALE_PRESETS[target])
    return true
end

local function createWindow()
    local frame = CreateFrame('Frame', 'OldKrakenHubFrame', UIParent, 'BasicFrameTemplateWithInset')
    frame:SetSize(WINDOW_WIDTH, WINDOW_HEIGHT)
    frame:SetPoint('CENTER')
    frame:SetMovable(true)
    frame:EnableMouse(true)
    frame:RegisterForDrag('LeftButton')
    frame:SetScript('OnDragStart', frame.StartMoving)
    frame:SetScript('OnDragStop', frame.StopMovingOrSizing)
    frame:SetClampedToScreen(true)
    OldKraken.UIStyle.Window(frame)
    local scaleBtn = CreateFrame('Button', nil, frame, 'UIPanelButtonTemplate')
    OldKraken.UIStyle.Button(scaleBtn, nil, {rounded = true})
    scaleBtn:SetSize(48, 22)
    scaleBtn:SetPoint('TOPRIGHT', frame, 'TOPRIGHT', -34, -4)
    local scaleLbl = type(scaleBtn.GetFontString) == 'function' and scaleBtn:GetFontString()
    if type(scaleLbl) == 'table' and OldKraken.UIStyle.Font then OldKraken.UIStyle.Font(scaleLbl, 11) end
    scaleBtn:RegisterForClicks('LeftButtonUp', 'RightButtonUp')
    scaleBtn:SetScript('OnClick', function(_, mouseButton)
        if mouseButton == 'RightButton' then
            applyScale(1.0)
            return
        end
        local current = savedScale()
        local nextScale = SCALE_PRESETS[1]
        for i, preset in ipairs(SCALE_PRESETS) do
            if math.abs(current - preset) < 0.03 then
                nextScale = SCALE_PRESETS[(i % #SCALE_PRESETS) + 1]
                break
            elseif preset > current then
                nextScale = preset
                break
            end
        end
        applyScale(nextScale)
    end)
    scaleBtn:SetScript('OnEnter', function(self)
        if GameTooltip then
            GameTooltip:SetOwner(self, 'ANCHOR_BOTTOM')
            GameTooltip:SetText(T('Масштаб вікна: ') .. math.floor(savedScale() * 100 + 0.5) .. '%')
            GameTooltip:AddLine(T('Лівий клік — змінити (85%–140%)'), 1, 1, 1, true)
            GameTooltip:AddLine(T('Правий клік — скинути на 100%'), 0.75, 0.82, 0.9, true)
            GameTooltip:AddLine(T('Ctrl + скрол — змінити масштаб'), 0.75, 0.82, 0.9, true)
            GameTooltip:Show()
        end
    end)
    scaleBtn:SetScript('OnLeave', function() if GameTooltip then GameTooltip:Hide() end end)
    Hub.scaleButton = scaleBtn

    local versionBtn = CreateFrame('Button', nil, frame, 'UIPanelButtonTemplate')
    OldKraken.UIStyle.Button(versionBtn, nil, {rounded = true})
    versionBtn:SetSize(116, 22)
    versionBtn:SetPoint('RIGHT', scaleBtn, 'LEFT', -6, 0)
    if type(versionBtn.SetBackdropColor) == 'function' then
        versionBtn:SetBackdropColor(0.04, 0.18, 0.10, 0.95)
    end
    if type(versionBtn.SetBackdropBorderColor) == 'function' then
        versionBtn:SetBackdropBorderColor(0.14, 0.55, 0.30, 0.85)
    end
    local versionLbl = type(versionBtn.GetFontString) == 'function' and versionBtn:GetFontString()
    if type(versionLbl) == 'table' and OldKraken.UIStyle.Font then OldKraken.UIStyle.Font(versionLbl, 11) end
    versionBtn:Hide()
    versionBtn:SetScript('OnClick', function()
        local comm = OldKraken.Communication
        local newest = comm and type(comm.GetNewestKnownVersion) == 'function' and comm:GetNewestKnownVersion()
        if type(Hub.ShowUpdateLink) == 'function' then Hub:ShowUpdateLink(newest) end
    end)
    versionBtn:SetScript('OnEnter', function(self)
        if not GameTooltip then return end
        local comm = OldKraken.Communication
        local newest, localVersion = comm and type(comm.GetNewestKnownVersion) == 'function' and comm:GetNewestKnownVersion()
        GameTooltip:SetOwner(self, 'ANCHOR_BOTTOM')
        GameTooltip:SetText(T('Доступне оновлення Old Kraken'))
        GameTooltip:AddLine(string.format(T('Ваша версія: %s'), tostring(localVersion or OldKraken.version or 'unknown')), 0.75, 0.82, 0.9, true)
        if newest then
            GameTooltip:AddLine(string.format(T('Найновіша у гільдії: %s'), tostring(newest)), 0.41, 0.86, 0.55, true)
        end
        GameTooltip:AddLine(T('Натисніть, щоб скопіювати посилання на CurseForge.'), 1, 1, 1, true)
        GameTooltip:Show()
    end)
    versionBtn:SetScript('OnLeave', function() if GameTooltip then GameTooltip:Hide() end end)
    Hub.versionButton = versionBtn

    function Hub.RefreshVersionIndicator()
        if not Hub.versionButton then return end
        local settings = OldKraken.DB and OldKraken.DB.settings
        local enabled = type(settings) ~= 'table' or settings.versionIndicator ~= false
        local comm = OldKraken.Communication
        local newest = enabled and comm and type(comm.GetNewestKnownVersion) == 'function' and comm:GetNewestKnownVersion()
        if newest then
            Hub.versionButton:SetText('|cff22c55e' .. T('Доступна ') .. newest .. '|r')
            Hub.versionButton:Show()
        else
            Hub.versionButton:Hide()
        end
    end
    Hub.RefreshVersionIndicator()

    local discordBtn = CreateFrame('Button', nil, frame, 'UIPanelButtonTemplate')
    OldKraken.UIStyle.Button(discordBtn, nil, {rounded = true})
    discordBtn:SetSize(164, 36)
    if type(discordBtn.SetBackdropColor) == 'function' then
        discordBtn:SetBackdropColor(0.13, 0.16, 0.32, 0.95)
    end
    if type(discordBtn.SetBackdropBorderColor) == 'function' then
        discordBtn:SetBackdropBorderColor(0.345, 0.396, 0.949, 0.85)
    end
    discordBtn:SetText('')
    local discordLabel = discordBtn:CreateFontString(nil, 'OVERLAY', 'GameFontNormal')
    if OldKraken.UIStyle.Font then OldKraken.UIStyle.Font(discordLabel, 14) end
    discordLabel:SetPoint('CENTER', discordBtn, 'CENTER', 11, 0)
    discordLabel:SetJustifyH('CENTER')
    discordLabel:SetText('Discord')
    local textColor = colors and colors.white or {1, 1, 1}
    discordLabel:SetTextColor(textColor[1], textColor[2], textColor[3])
    discordBtn.label = discordLabel

    local baseMedia = 'Interface\\AddOns\\' .. (OldKraken and OldKraken.name or 'OldKraken') .. '\\Media\\'
    local discordIcon = discordBtn:CreateTexture(nil, 'OVERLAY')
    discordIcon:SetSize(16, 16)
    discordIcon:SetPoint('RIGHT', discordLabel, 'LEFT', -6, 0)
    discordIcon:SetTexture(baseMedia .. 'IconDiscord.tga')
    if type(discordIcon.SetVertexColor) == 'function' then
        discordIcon:SetVertexColor(0.478, 0.541, 0.980, 1)
    end
    discordBtn.icon = discordIcon
    discordBtn:Hide()
    discordBtn:SetScript('OnClick', function()
        if type(Hub.ShowDiscordLink) == 'function' then Hub:ShowDiscordLink() end
    end)
    discordBtn:SetScript('OnEnter', function(self)
        if not GameTooltip then return end
        GameTooltip:SetOwner(self, 'ANCHOR_RIGHT')
        GameTooltip:SetText(T('Discord гільдії'))
        GameTooltip:AddLine(T('Натисніть, щоб скопіювати запрошення до Discord.'), 1, 1, 1, true)
        GameTooltip:Show()
    end)
    discordBtn:SetScript('OnLeave', function() if GameTooltip then GameTooltip:Hide() end end)
    Hub.discordButton = discordBtn

    function Hub.RefreshDiscordButton()
        if not Hub.discordButton then return end
        local comm = OldKraken.Communication
        local visible = comm and type(comm.IsGuildDiscordVisible) == 'function' and comm:IsGuildDiscordVisible()
        if type(Hub.discordButton.SetShown) == 'function' then
            Hub.discordButton:SetShown(visible == true)
        elseif visible then
            Hub.discordButton:Show()
        else
            Hub.discordButton:Hide()
        end
    end
    Hub.RefreshDiscordButton()
    layoutNavButtons()

    if type(OldKraken.On) == 'function' and not Hub.versionListenerRegistered then
        Hub.versionListenerRegistered = true
        OldKraken:On('VERSION_STATUS_CHANGED', Hub.RefreshVersionIndicator)
        OldKraken:On('VERSION_SETTING_CHANGED', Hub.RefreshVersionIndicator)
        OldKraken:On('GUILD_DISCORD_CHANGED', Hub.RefreshDiscordButton)
        OldKraken:On('FESTIVE_DECOR_SETTING', function()
            if type(Hub.RefreshFestiveDecor) == 'function' then Hub.RefreshFestiveDecor() end
        end)
        OldKraken:On('COMPATIBILITY_GATE_CHANGED', function()
            if Hub.frame and Hub.frame:IsShown() and Hub.currentPage then
                Hub:ShowPage(Hub.currentPage)
            end
        end)
    end

    frame:EnableMouseWheel(true)
    frame:SetScript('OnMouseWheel', function(_, delta) Hub:HandleScaleWheel(delta) end)
    local MOVE_FADE_ALPHA = 0.55
    local playerMoving = false
    function Hub.RefreshMoveFade()
        if not frame or type(frame.SetAlpha) ~= 'function' then return end
        local settings = OldKraken.DB and OldKraken.DB.settings
        local enabled = type(settings) ~= 'table' or settings.fadeHubWhileMoving ~= false
        local shown = type(frame.IsShown) == 'function' and frame:IsShown()
        if shown and enabled and playerMoving then
            frame:SetAlpha(MOVE_FADE_ALPHA)
        else
            frame:SetAlpha(1)
        end
    end
    local moveFadeFrame = CreateFrame('Frame', nil, frame)
    if moveFadeFrame and type(moveFadeFrame.RegisterEvent) == 'function' then
        pcall(moveFadeFrame.RegisterEvent, moveFadeFrame, 'PLAYER_STARTED_MOVING')
        pcall(moveFadeFrame.RegisterEvent, moveFadeFrame, 'PLAYER_STOPPED_MOVING')
        moveFadeFrame:SetScript('OnEvent', function(_, ev)
            if ev == 'PLAYER_STARTED_MOVING' then
                playerMoving = true
            elseif ev == 'PLAYER_STOPPED_MOVING' then
                playerMoving = false
            end
            Hub.RefreshMoveFade()
        end)
    end
    if type(frame.HookScript) == 'function' then
        frame:HookScript('OnShow', function() Hub.RefreshMoveFade() end)
    end
    table.insert(UISpecialFrames, 'OldKrakenHubFrame')
    frame:HookScript('OnHide', function()
        if type(frame.SetAlpha) == 'function' then frame:SetAlpha(1) end
        for _, page in ipairs(Hub.pageOrder) do
            if page.frame then page.frame:Hide() end
        end
    end)

    OldKraken.UIStyle.Panel(frame, 1, -(HEADER_HEIGHT + 1), SIDEBAR_WIDTH - 1, WINDOW_HEIGHT - HEADER_HEIGHT - 2)
    Hub.brandMark = CreateFrame('Frame', nil, frame)
    Hub.brandMark:SetSize(40, 40)
    Hub.brandMark:SetPoint('TOPLEFT', frame, 'TOPLEFT', 14, -(HEADER_HEIGHT + 17))
    Hub.brandMark.texture = Hub.brandMark:CreateTexture(nil, 'ARTWORK')
    Hub.brandMark.texture:SetAllPoints(Hub.brandMark)
    Hub.brandMark.texture:SetTexture(OldKraken.UIStyle.EmblemPath())
    if OldKraken.UIStyle.ApplySantaHat then
        Hub.brandMark.santaHat = OldKraken.UIStyle.ApplySantaHat(Hub.brandMark, Hub.brandMark, 42, 11, 17)
    end

    if type(frame.CreateTexture) == 'function' then
        local bannerTex = frame:CreateTexture(nil, 'OVERLAY', nil, 2)
        bannerTex:SetPoint('TOPLEFT', frame, 'TOPLEFT', 2, 0)
        bannerTex:SetSize(WINDOW_WIDTH - 4, 58)
        bannerTex:Hide()
        Hub.festiveBannerTex = bannerTex

        local bannerGlow = frame:CreateTexture(nil, 'OVERLAY', nil, 1)
        bannerGlow:SetPoint('TOPLEFT', frame, 'TOPLEFT', 2, -1)
        bannerGlow:SetSize(WINDOW_WIDTH - 4, 58)
        bannerGlow:Hide()
        Hub.festiveBannerGlow = bannerGlow

        local glowFrame = CreateFrame('Frame', nil, frame)
        local glowElapsed = 0
        glowFrame:SetScript('OnUpdate', function(_, elapsed)
            if not frame:IsShown() then return end
            glowElapsed = glowElapsed + (elapsed or 0)
            local alpha = 0.55 + 0.35 * math.sin(glowElapsed * 2.2)
            if type(bannerGlow.SetAlpha) == 'function' and bannerGlow:IsShown() then
                bannerGlow:SetAlpha(alpha)
            end
        end)
        Hub.festiveGlowFrame = glowFrame
    end

    local HOLIDAY_BANNERS = {
        winter = { tex = 'WinterSnow.tga', h = 58 },
        halloween = { tex = 'HalloweenWebs.tga', glow = 'HalloweenGlow.tga', h = 58 },
        independence = { tex = 'IndependenceRibbon.tga', h = 42 },
        easter = { tex = 'SpringBlossom.tga', h = 58 },
    }

    function Hub.RefreshFestiveDecor()
        local style = OldKraken.UIStyle
        local holiday = style and type(style.GetActiveHoliday) == 'function' and style.GetActiveHoliday() or nil
        local enabled = style and type(style.IsFestiveEnabled) == 'function' and style.IsFestiveEnabled()
        local showAccessory = (holiday ~= nil)
        if Hub.brandMark then
            local brandTex = Hub.brandMark.texture
            if brandTex and type(brandTex.SetTexture) == 'function' then
                if holiday == 'halloween' then
                    brandTex:SetTexture(baseMedia .. 'HalloweenKraken.tga')
                elseif holiday == 'easter' then
                    brandTex:SetTexture(baseMedia .. 'EasterKraken.tga')
                elseif holiday == 'independence' then
                    brandTex:SetTexture(baseMedia .. 'TridentBadge.tga')
                else
                    brandTex:SetTexture(style.EmblemPath and style.EmblemPath() or (baseMedia .. 'OldKrakenKraken.tga'))
                end
            end
            local hat = rawget(Hub.brandMark, 'santaHat')
            local showHatOverlay = (holiday == 'winter')
            if showHatOverlay and not hat and style.ApplySantaHat then
                hat = style.ApplySantaHat(Hub.brandMark, Hub.brandMark, 42, 11, 17)
                Hub.brandMark.santaHat = hat
            end
            if type(hat) == 'table' then
                if showHatOverlay and style.GetHolidayAccessoryPath and type(hat.SetTexture) == 'function' then
                    hat:SetTexture(style.GetHolidayAccessoryPath(holiday))
                end
                if showHatOverlay and type(hat.ClearAllPoints) == 'function' and type(hat.SetPoint) == 'function' then
                    hat:ClearAllPoints()
                    hat:SetPoint('CENTER', Hub.brandMark, 'CENTER', 11, 17)
                end
                if type(hat.SetShown) == 'function' then hat:SetShown(showHatOverlay) end
            end
        end
        local cfg = enabled and holiday and HOLIDAY_BANNERS[holiday] or nil
        if Hub.festiveBannerTex then
            if cfg and cfg.tex then
                Hub.festiveBannerTex:SetSize(WINDOW_WIDTH - 4, cfg.h or 34)
                Hub.festiveBannerTex:SetTexture(baseMedia .. cfg.tex)
                Hub.festiveBannerTex:Show()
            else
                Hub.festiveBannerTex:Hide()
            end
        end
        if Hub.festiveBannerGlow then
            if cfg and cfg.glow then
                Hub.festiveBannerGlow:SetSize(WINDOW_WIDTH - 4, cfg.h or 34)
                Hub.festiveBannerGlow:SetTexture(baseMedia .. cfg.glow)
                Hub.festiveBannerGlow:Show()
            else
                Hub.festiveBannerGlow:Hide()
            end
        end
        if Hub.festiveGlowFrame and type(Hub.festiveGlowFrame.SetShown) == 'function' then
            Hub.festiveGlowFrame:SetShown(cfg ~= nil and cfg.glow ~= nil)
        end
    end
    Hub.RefreshFestiveDecor()

    local brand = frame:CreateFontString(nil, 'OVERLAY', 'GameFontNormalLarge')
    if OldKraken.UIStyle.Font then OldKraken.UIStyle.Font(brand, 15, true) end
    brand:SetPoint('TOPLEFT', frame, 'TOPLEFT', 64, -(HEADER_HEIGHT + 20))
    brand:SetWidth(112)
    brand:SetJustifyH('LEFT')
    brand:SetWordWrap(false)
    if OldKraken.BindGuildTitle then
        OldKraken.BindGuildTitle(frame, nil, brand)
    else
        brand:SetText('Old Kraken')
    end
    brand:SetTextColor(colors.brandGold[1], colors.brandGold[2], colors.brandGold[3])

    local subtitle = frame:CreateFontString(nil, 'OVERLAY', 'GameFontNormalSmall')
    if OldKraken.UIStyle.Font then OldKraken.UIStyle.Font(subtitle, 11) end
    subtitle:SetPoint('TOPLEFT', brand, 'BOTTOMLEFT', 0, -3)
    subtitle:SetText(T('ГІЛЬДІЙНИЙ ЦЕНТР'))
    subtitle:SetTextColor(colors.mutedText[1], colors.mutedText[2], colors.mutedText[3])

    Hub.content = CreateFrame('Frame', nil, frame)
    Hub.content:SetSize(CONTENT_WIDTH, CONTENT_HEIGHT)
    Hub.content:SetPoint('TOPLEFT', frame, 'TOPLEFT', 1 + SIDEBAR_WIDTH, -(HEADER_HEIGHT + 1))
    Hub.contentTitle = Hub.content:CreateFontString(nil, 'OVERLAY', 'GameFontNormalLarge')
    Hub.contentTitle:SetPoint('TOPLEFT', Hub.content, 'TOPLEFT', PAD_X, -(PAD_TOP + 2))
    Hub.contentTitle:SetTextColor(colors.brandGold[1], colors.brandGold[2], colors.brandGold[3])
    if OldKraken.UIStyle.Font then OldKraken.UIStyle.Font(Hub.contentTitle, 22) end
    Hub.contentRule = Hub.content:CreateTexture(nil, 'ARTWORK')
    Hub.contentRule:SetPoint('TOPLEFT', Hub.content, 'TOPLEFT', PAD_X, -(PAD_TOP + TITLE_HEIGHT + 2))
    Hub.contentRule:SetSize(PAGE_WIDTH, 2)
    Hub.contentRule:SetColorTexture(0.88, 0.69, 0.32, 0.45)

    local gateOverlay = CreateFrame('Frame', nil, Hub.content)
    gateOverlay:SetSize(CONTENT_WIDTH, CONTENT_HEIGHT)
    gateOverlay:SetPoint('TOPLEFT', Hub.content, 'TOPLEFT', 0, 0)
    if type(gateOverlay.EnableMouse) == 'function' then gateOverlay:EnableMouse(true) end
    if type(gateOverlay.SetFrameLevel) == 'function' and type(Hub.content.GetFrameLevel) == 'function' then
        gateOverlay:SetFrameLevel((Hub.content:GetFrameLevel() or 1) + 10)
    end
    OldKraken.UIStyle.Panel(gateOverlay, PAD_X, -(PAD_TOP + TITLE_HEIGHT + 16), PAGE_WIDTH, 180)
    local gateTitle = gateOverlay:CreateFontString(nil, 'OVERLAY', 'GameFontNormalLarge')
    gateTitle:SetPoint('TOPLEFT', gateOverlay, 'TOPLEFT', PAD_X + 20, -(PAD_TOP + TITLE_HEIGHT + 36))
    if OldKraken.UIStyle.Font then OldKraken.UIStyle.Font(gateTitle, 16, true) end
    gateTitle:SetTextColor(colors.brandGold[1], colors.brandGold[2], colors.brandGold[3])
    gateTitle:SetText(T('Версія аддона застаріла'))
    gateOverlay.title = gateTitle

    local gateReason = gateOverlay:CreateFontString(nil, 'OVERLAY', 'GameFontHighlight')
    gateReason:SetPoint('TOPLEFT', gateTitle, 'BOTTOMLEFT', 0, -10)
    gateReason:SetWidth(PAGE_WIDTH - 40)
    gateReason:SetJustifyH('LEFT')
    if OldKraken.UIStyle.Font then OldKraken.UIStyle.Font(gateReason, 13) end
    gateReason:SetText(T('Для продовження роботи в інтерфейсі оновіть Old Kraken на CurseForge.'))
    gateOverlay.reason = gateReason

    local gateVersions = gateOverlay:CreateFontString(nil, 'OVERLAY', 'GameFontHighlightSmall')
    gateVersions:SetPoint('TOPLEFT', gateReason, 'BOTTOMLEFT', 0, -10)
    gateVersions:SetWidth(PAGE_WIDTH - 40)
    gateVersions:SetJustifyH('LEFT')
    if OldKraken.UIStyle.Font then OldKraken.UIStyle.Font(gateVersions, 12) end
    if colors and colors.mutedText then gateVersions:SetTextColor(colors.mutedText[1], colors.mutedText[2], colors.mutedText[3]) end
    gateOverlay.versionsText = gateVersions

    local gateButton = CreateFrame('Button', nil, gateOverlay, 'UIPanelButtonTemplate')
    OldKraken.UIStyle.Button(gateButton, nil, {rounded = true})
    gateButton:SetSize(290, 30)
    gateButton:SetPoint('TOPLEFT', gateVersions, 'BOTTOMLEFT', 0, -16)
    gateButton:SetText(T('Скопіювати посилання на оновлення'))
    gateButton:SetScript('OnClick', function()
        if type(Hub.ShowUpdateLink) == 'function' then Hub:ShowUpdateLink(gateOverlay.minVersion) end
    end)
    gateOverlay.updateButton = gateButton
    gateOverlay:Hide()
    Hub.gateOverlay = gateOverlay

    Hub.frame = frame
    applyScale(savedScale())
    for _, page in ipairs(Hub.pageOrder) do createPageButton(page) end
    return frame
end

function Hub:ShowCopyLink(titleText, url, hintText, anchorFrame)
    if not self.frame then createWindow() end
    if not self.updateBox then
        local box = CreateFrame('Frame', nil, self.frame)
        box:SetSize(430, 92)
        if type(box.SetFrameLevel) == 'function' and type(self.frame.GetFrameLevel) == 'function' then
            box:SetFrameLevel((self.frame:GetFrameLevel() or 1) + 20)
        end
        OldKraken.UIStyle.Panel(box, 0, 0, 430, 92)
        local title = box:CreateFontString(nil, 'OVERLAY', 'GameFontNormal')
        title:SetPoint('TOPLEFT', box, 'TOPLEFT', 12, -10)
        if OldKraken.UIStyle.Font then OldKraken.UIStyle.Font(title, 13, true) end
        title:SetTextColor(colors.brandGold[1], colors.brandGold[2], colors.brandGold[3])
        box.title = title

        local closeBtn = CreateFrame('Button', nil, box, 'UIPanelButtonTemplate')
        OldKraken.UIStyle.Button(closeBtn, nil, {rounded = true})
        closeBtn:SetText('X')
        closeBtn:SetSize(22, 22)
        closeBtn:SetPoint('TOPRIGHT', box, 'TOPRIGHT', -8, -8)
        closeBtn:SetScript('OnClick', function() box:Hide() end)

        local input = CreateFrame('EditBox', nil, box, 'InputBoxTemplate')
        OldKraken.UIStyle.Input(input)
        input:SetSize(406, 26)
        input:SetPoint('TOPLEFT', box, 'TOPLEFT', 12, -36)
        input:SetAutoFocus(false)
        if type(input.SetTextInsets) == 'function' then input:SetTextInsets(8, 8, 0, 0) end
        input:SetScript('OnEscapePressed', function() box:Hide() end)
        input:SetScript('OnKeyDown', function(_, key)
            if type(key) == 'string' and key:upper() == 'C' and type(IsControlKeyDown) == 'function' and IsControlKeyDown() then
                if C_Timer and type(C_Timer.After) == 'function' then
                    C_Timer.After(0.05, function() box:Hide() end)
                else
                    box:Hide()
                end
            end
        end)
        box.input = input

        local hint = box:CreateFontString(nil, 'OVERLAY', 'GameFontHighlightSmall')
        hint:SetPoint('TOPLEFT', box, 'TOPLEFT', 12, -68)
        if OldKraken.UIStyle.Font then OldKraken.UIStyle.Font(hint, 11) end
        if colors and colors.mutedText then hint:SetTextColor(colors.mutedText[1], colors.mutedText[2], colors.mutedText[3]) end
        box.hint = hint
        box:Hide()
        self.updateBox = box
    end
    if type(self.updateBox.ClearAllPoints) == 'function' then
        self.updateBox:ClearAllPoints()
    end
    if anchorFrame then
        self.updateBox:SetPoint('BOTTOMLEFT', anchorFrame, 'BOTTOMRIGHT', 10, 0)
    else
        self.updateBox:SetPoint('TOPRIGHT', self.frame, 'TOPRIGHT', -18, -36)
    end
    self.updateBox.title:SetText(titleText or '')
    self.updateBox.hint:SetText(hintText or '')
    self.updateBox.input:SetText(url or '')
    self.updateBox:Show()
    if type(self.updateBox.input.HighlightText) == 'function' then self.updateBox.input:HighlightText() end
    if type(self.updateBox.input.SetFocus) == 'function' then self.updateBox.input:SetFocus() end
end

function Hub:ShowUpdateLink(newest)
    local comm = OldKraken.Communication
    local url = (comm and comm.UPDATE_URL) or 'https://www.curseforge.com/wow/addons/old-kraken'
    local title = newest and (T('Оновлення Old Kraken: ') .. tostring(newest)) or T('Сторінка Old Kraken на CurseForge')
    self:ShowCopyLink(title, url, T('Натисніть Ctrl+C, щоб скопіювати посилання на CurseForge.'))
end

function Hub:ShowDiscordLink()
    local comm = OldKraken.Communication
    local cfg = comm and type(comm.GetGuildDiscordConfig) == 'function' and comm:GetGuildDiscordConfig()
    if not cfg or not cfg.enabled or type(cfg.url) ~= 'string' or cfg.url == '' then return end
    self:ShowCopyLink(T('Discord гільдії'), cfg.url, T('Натисніть Ctrl+C, щоб скопіювати посилання на Discord.'), self.discordButton)
end

function Hub:ShowPage(key)
    local page = self.pages[key]
    assert(page, 'Unknown UI page: ' .. tostring(key))

    if not self.frame then createWindow() end
    local comm = OldKraken.Communication
    local gate = comm and type(comm.GetCompatibilityGateState) == 'function' and comm:GetCompatibilityGateState()
    if gate and gate.blocked then
        self.currentPage = key
        self.contentTitle:SetText(T('Оновлення Old Kraken'))
        for _, item in ipairs(self.pageOrder) do
            if item.frame then item.frame:Hide() end
        end
        updateButtons()
        if self.gateOverlay then
            self.gateOverlay.minVersion = gate.minVersion
            self.gateOverlay.versionsText:SetText(string.format(
                T('Ваша версія: %s · Мінімально підтримувана: %s'),
                tostring(gate.localVersion or 'unknown'),
                tostring(gate.minVersion or '')
            ))
            self.gateOverlay:Show()
        end
        applyScale(savedScale())
        self.frame:Show()
        return self.gateOverlay
    end
    if self.gateOverlay then self.gateOverlay:Hide() end

    if not page.frame then
        page.frame = page.create(self.content)
        assert(page.frame, 'UI page factory returned no frame: ' .. key)
        page.frame:ClearAllPoints()
        page.frame:SetPoint('TOPLEFT', self.content, 'TOPLEFT', PAD_X, -PAD_TOP)
    end

    self.currentPage = key
    self.contentTitle:SetText(T(page.title))
    for _, item in ipairs(self.pageOrder) do
        if item.frame then item.frame:SetShown(item == page) end
    end
    updateButtons()
    applyScale(savedScale())
    self.frame:Show()
    page.frame:Show()
    if type(self.RefreshDiscordButton) == 'function' then self.RefreshDiscordButton() end
    if comm and type(comm.QueryGuildDiscord) == 'function' then comm:QueryGuildDiscord(false) end
    return page.frame
end

function Hub:Toggle(key)
    key = key or self.pageOrder[1] and self.pageOrder[1].key
    assert(key, 'No UI pages are registered')
    if self.frame and self.frame:IsShown() and self.currentPage == key then
        self.frame:Hide()
    else
        self:ShowPage(key)
    end
end

local function createSettings(parent)
    local page = CreateFrame('Frame', nil, parent)
    page:SetSize(PAGE_WIDTH, PAGE_HEIGHT)
    local colors = OldKraken.UIStyle and OldKraken.UIStyle.Colors
    if OldKraken.UIStyle and OldKraken.UIStyle.Panel then
        OldKraken.UIStyle.Panel(page, 0, -48, 560, 140)
        OldKraken.UIStyle.Panel(page, 0, -200, 560, 192)
        OldKraken.UIStyle.Panel(page, 0, -404, 560, 154)
        OldKraken.UIStyle.Panel(page, 576, -48, 324, 316)
    end

    local label = page:CreateFontString(nil, 'OVERLAY', 'GameFontNormal')
    label:SetPoint('TOPLEFT', page, 'TOPLEFT', 18, -58)
    if OldKraken.UIStyle.Font then OldKraken.UIStyle.Font(label, 15, true) end
    label:SetText(T('Мова інтерфейсу'))

    local function button(text, x, y, width)
        local control = CreateFrame('Button', nil, page, 'UIPanelButtonTemplate')
        OldKraken.UIStyle.Button(control, nil, {rounded = true})
        control:SetSize(width, 32)
        control:SetPoint('TOPLEFT', page, 'TOPLEFT', x, y)
        control:SetText(text)
        return control
    end

    local ukrainian = button('Українська', 18, -82, 136)
    local english = button('English', 164, -82, 136)
    local apply = button(T('Застосувати й перезавантажити'), 18, -144, 282)
    local hint = page:CreateFontString(nil, 'OVERLAY', 'GameFontHighlightSmall')
    hint:SetPoint('TOPLEFT', page, 'TOPLEFT', 18, -120)
    if OldKraken.UIStyle.Font then OldKraken.UIStyle.Font(hint, 12) end
    if colors and colors.mutedText then hint:SetTextColor(colors.mutedText[1], colors.mutedText[2], colors.mutedText[3]) end
    hint:SetText(T('Зміна мови перезавантажить інтерфейс WoW.'))

    local alertsLabel = page:CreateFontString(nil, 'OVERLAY', 'GameFontNormal')
    alertsLabel:SetPoint('TOPLEFT', page, 'TOPLEFT', 18, -212)
    if OldKraken.UIStyle.Font then OldKraken.UIStyle.Font(alertsLabel, 15, true) end
    alertsLabel:SetText(T('Сповіщення'))

    local function toggle(text, x, y, width)
        if OldKraken.UIStyle and type(OldKraken.UIStyle.Toggle) == 'function' then
            return OldKraken.UIStyle.Toggle(page, text, x, y, width)
        end
        return button(text, x, y, width)
    end

    local smartButton = toggle(T('Розумні сповіщення'), 18, -236, 256)
    local level60Button = toggle(T('Вітання з 60 рівнем'), 286, -236, 256)
    smartButton:SetScript('OnEnter', function(self)
        if GameTooltip then
            GameTooltip:SetOwner(self, 'ANCHOR_RIGHT')
            GameTooltip:SetText(T('Розумні сповіщення'))
            GameTooltip:AddLine(T('Автоматично приглушувати фонові банери в данжах і рейдах та відкладати заявки під час бою.'), 1, 1, 1, true)
            GameTooltip:Show()
        end
    end)
    smartButton:SetScript('OnLeave', function() if GameTooltip then GameTooltip:Hide() end end)

    local function refreshSmartButton()
        local settings = OldKraken.DB and OldKraken.DB.settings
        local enabled = type(settings) ~= 'table' or settings.smartNotifications ~= false
        if rawget(smartButton, 'isOldKrakenToggle') then
            smartButton:SetChecked(enabled)
        else
            smartButton:SetText(T('Розумні сповіщення') .. ': ' .. (enabled and ('|cff69dc8c' .. T('увімк.') .. '|r') or ('|cff9aa5b1' .. T('вимк.') .. '|r')))
        end
    end
    smartButton:SetScript('OnClick', function()
        local settings = OldKraken.DB and OldKraken.DB.settings
        if type(settings) ~= 'table' then return end
        settings.smartNotifications = settings.smartNotifications == false
        refreshSmartButton()
    end)

    local groupFinderButton = toggle(T('Пошук груп'), 18, -274, 256)
    local guildEventsButton = toggle(T('Події гільдії'), 286, -274, 256)
    local workshopButton = toggle(T('Замовлення Майстерні'), 18, -312, 256)
    local previewButton = button('', 18, -350, 256)
    local resetPositionsButton = button(T('Скинути позиції банерів'), 286, -350, 256)

    local uiToolsLabel = page:CreateFontString(nil, 'OVERLAY', 'GameFontNormal')
    uiToolsLabel:SetPoint('TOPLEFT', page, 'TOPLEFT', 18, -416)
    if OldKraken.UIStyle.Font then OldKraken.UIStyle.Font(uiToolsLabel, 15, true) end
    uiToolsLabel:SetText(T('Інтерфейс та інструменти'))

    local minimapButton = toggle(T('Кнопка на мінімапі'), 18, -440, 256)
    local gameMenuButton = toggle(T('Кнопка в ігровому меню'), 286, -440, 256)
    local fadeMovingButton = toggle(T('Прозорість у русі'), 18, -478, 256)
    local festiveButton = toggle(T('Святкове оформлення'), 286, -478, 256)
    local itemLinksButton = toggle(T('Назви посилань у чаті'), 18, -516, 256)
    local raidCooldownsButton = toggle(T('Кулдауни рейду'), 286, -516, 256)

    local versionLabel = page:CreateFontString(nil, 'OVERLAY', 'GameFontHighlightSmall')
    versionLabel:SetPoint('TOPLEFT', page, 'TOPLEFT', 18, -572)
    versionLabel:SetWidth(524)
    versionLabel:SetJustifyH('LEFT')
    if OldKraken.UIStyle.Font then OldKraken.UIStyle.Font(versionLabel, 13) end
    if colors and colors.mutedText then versionLabel:SetTextColor(colors.mutedText[1], colors.mutedText[2], colors.mutedText[3]) end
    minimapButton:SetScript('OnEnter', function(self)
        if GameTooltip then
            GameTooltip:SetOwner(self, 'ANCHOR_RIGHT')
            GameTooltip:SetText(T('Кнопка на мінімапі'))
            GameTooltip:AddLine(T('Підказка: відкривайте Old Kraken командою /okr або кнопкою у вікні гільдії.'), 1, 1, 1, true)
            GameTooltip:Show()
        end
    end)
    minimapButton:SetScript('OnLeave', function() if GameTooltip then GameTooltip:Hide() end end)
    itemLinksButton:SetScript('OnEnter', function(self)
        if GameTooltip then
            GameTooltip:SetOwner(self, 'ANCHOR_RIGHT')
            GameTooltip:SetText(T('Назви посилань у чаті'))
            GameTooltip:AddLine(T('Підміняє видимі назви посилань (предмети, закляття, рецепти, завдання) у чаті на мову вашого клієнта (без обміну даними між гравцями).'), 1, 1, 1, true)
            GameTooltip:Show()
        end
    end)
    itemLinksButton:SetScript('OnLeave', function() if GameTooltip then GameTooltip:Hide() end end)
    local previewKinds = {'group', 'request', 'event', 'workshop'}
    local previewLabels = {'група', 'заявка', 'подія', 'майстерня'}
    local previewIndex = 1
    local function isGroupAlertsOn()
        local finder = OldKraken.GroupFinder
        if finder and type(finder.GroupAlertsEnabled) == 'function' then return finder:GroupAlertsEnabled() end
        local settings = OldKraken.DB and OldKraken.DB.settings
        return type(settings) ~= 'table' or settings.groupFinderNotifications ~= false
    end
    local function isEventAlertsOn()
        local events = OldKraken.GuildEvents
        if events and type(events.AlertsEnabled) == 'function' then return events:AlertsEnabled() end
        local settings = OldKraken.DB and OldKraken.DB.settings
        return type(settings) ~= 'table' or settings.guildEventNotifications ~= false
    end
    local function setToggle(control, baseText, enabled)
        if rawget(control, 'isOldKrakenToggle') then
            control:SetChecked(enabled)
        else
            control:SetText(baseText .. ': ' .. (enabled and ('|cff69dc8c' .. T('увімк.') .. '|r') or ('|cff9aa5b1' .. T('вимк.') .. '|r')))
        end
    end
    local function refreshAlertButtons()
        local settings = OldKraken.DB and OldKraken.DB.settings
        refreshSmartButton()
        setToggle(groupFinderButton, T('Пошук груп'), isGroupAlertsOn())
        setToggle(guildEventsButton, T('Події гільдії'), isEventAlertsOn())
        setToggle(workshopButton, T('Замовлення Майстерні'), type(settings) ~= 'table' or settings.workshopOrderAlerts ~= false)
        setToggle(minimapButton, T('Кнопка на мінімапі'), type(settings) ~= 'table' or settings.showMinimapButton ~= false)
        setToggle(itemLinksButton, T('Назви посилань у чаті'), type(settings) == 'table' and settings.localizeItemLinks == true)
        setToggle(gameMenuButton, T('Кнопка в ігровому меню'), type(settings) ~= 'table' or settings.showGameMenuButton ~= false)
        setToggle(festiveButton, T('Святкове оформлення'), type(settings) ~= 'table' or settings.festiveDecor ~= false)
        setToggle(level60Button, T('Вітання з 60 рівнем'), type(settings) ~= 'table' or settings.guildLevel60Alerts ~= false)
        setToggle(fadeMovingButton, T('Прозорість у русі'), type(settings) ~= 'table' or settings.fadeHubWhileMoving ~= false)
        local rcEnabled = OldKraken.RaidCooldowns and type(OldKraken.RaidCooldowns.IsEnabled) == 'function' and OldKraken.RaidCooldowns:IsEnabled() or false
        setToggle(raidCooldownsButton, T('Кулдауни рейду'), rcEnabled)
        previewButton:SetText(T('Тест банера: ') .. T(previewLabels[previewIndex]))
        local comm = OldKraken.Communication
        local newest, localVersion = comm and type(comm.GetNewestKnownVersion) == 'function' and comm:GetNewestKnownVersion()
        local localText = tostring(localVersion or OldKraken.version or 'unknown')
        if newest then
            versionLabel:SetText(string.format(T('Версія аддона: %s'), localText) .. ' |cff22c55e' .. string.format(T('(доступна %s)'), newest) .. '|r')
        else
            versionLabel:SetText(string.format(T('Версія аддона: %s'), localText))
        end
        if type(Hub.RefreshVersionIndicator) == 'function' then Hub.RefreshVersionIndicator() end
    end
    groupFinderButton:SetScript('OnClick', function()
        local finder = OldKraken.GroupFinder
        if finder and type(finder.SetGroupAlertsEnabled) == 'function' then
            finder:SetGroupAlertsEnabled(not isGroupAlertsOn())
        else
            local settings = OldKraken.DB and OldKraken.DB.settings
            if type(settings) ~= 'table' then return end
            settings.groupFinderNotifications = not isGroupAlertsOn()
            if type(OldKraken.Fire) == 'function' then OldKraken:Fire('GROUP_FINDER_ALERT_SETTING') end
        end
        refreshAlertButtons()
    end)
    guildEventsButton:SetScript('OnClick', function()
        local events = OldKraken.GuildEvents
        if events and type(events.SetAlertsEnabled) == 'function' then
            events:SetAlertsEnabled(not isEventAlertsOn())
        else
            local settings = OldKraken.DB and OldKraken.DB.settings
            if type(settings) ~= 'table' then return end
            settings.guildEventNotifications = not isEventAlertsOn()
            if type(OldKraken.Fire) == 'function' then OldKraken:Fire('GUILD_EVENTS_ALERT_SETTING') end
        end
        refreshAlertButtons()
    end)
    workshopButton:SetScript('OnClick', function()
        local settings = OldKraken.DB and OldKraken.DB.settings
        if type(settings) ~= 'table' then return end
        settings.workshopOrderAlerts = settings.workshopOrderAlerts == false
        if type(OldKraken.Fire) == 'function' then OldKraken:Fire('WORKSHOP_ALERT_SETTING') end
        refreshAlertButtons()
    end)
    level60Button:SetScript('OnClick', function()
        local settings = OldKraken.DB and OldKraken.DB.settings
        if type(settings) ~= 'table' then return end
        settings.guildLevel60Alerts = settings.guildLevel60Alerts == false
        refreshAlertButtons()
    end)
    raidCooldownsButton:SetScript('OnClick', function()
        local rc = OldKraken.RaidCooldowns
        if rc and type(rc.SetEnabled) == 'function' and type(rc.IsEnabled) == 'function' then
            rc:SetEnabled(not rc:IsEnabled())
        end
        refreshAlertButtons()
    end)
    raidCooldownsButton:SetScript('OnEnter', function(self)
        if GameTooltip then
            GameTooltip:SetOwner(self, 'ANCHOR_TOP')
            GameTooltip:SetText(T('Кулдауни рейду'))
            GameTooltip:AddLine(T('Автоматично показує компактну панель ключових рейдових кулдаунів у рейді (Ctrl + колесо миші — масштаб, /okr cd test20 — прев’ю).'), 1, 1, 1, true)
            GameTooltip:Show()
        end
    end)
    raidCooldownsButton:SetScript('OnLeave', function() if GameTooltip then GameTooltip:Hide() end end)
    fadeMovingButton:SetScript('OnClick', function()
        local settings = OldKraken.DB and OldKraken.DB.settings
        if type(settings) ~= 'table' then return end
        settings.fadeHubWhileMoving = settings.fadeHubWhileMoving == false
        if type(Hub.RefreshMoveFade) == 'function' then Hub.RefreshMoveFade() end
        refreshAlertButtons()
    end)
    fadeMovingButton:SetScript('OnEnter', function(self)
        if GameTooltip then
            GameTooltip:SetOwner(self, 'ANCHOR_RIGHT')
            GameTooltip:SetText(T('Прозорість у русі'))
            GameTooltip:AddLine(T('Як на карті світу: вікно стає напівпрозорим під час руху персонажа й повертається до 100% після зупинки.'), 1, 1, 1, true)
            GameTooltip:Show()
        end
    end)
    fadeMovingButton:SetScript('OnLeave', function() if GameTooltip then GameTooltip:Hide() end end)
    minimapButton:SetScript('OnClick', function()
        local settings = OldKraken.DB and OldKraken.DB.settings
        if type(settings) ~= 'table' then return end
        settings.showMinimapButton = settings.showMinimapButton == false
        if type(OldKraken.Fire) == 'function' then OldKraken:Fire('MINIMAP_BUTTON_SETTING') end
        refreshAlertButtons()
    end)
    itemLinksButton:SetScript('OnClick', function()
        local settings = OldKraken.DB and OldKraken.DB.settings
        if type(settings) ~= 'table' then return end
        settings.localizeItemLinks = not (settings.localizeItemLinks == true)
        if type(OldKraken.Fire) == 'function' then OldKraken:Fire('ITEM_LINK_LOCALE_SETTING') end
        refreshAlertButtons()
    end)
    gameMenuButton:SetScript('OnClick', function()
        local settings = OldKraken.DB and OldKraken.DB.settings
        if type(settings) ~= 'table' then return end
        settings.showGameMenuButton = settings.showGameMenuButton == false
        if type(OldKraken.Fire) == 'function' then OldKraken:Fire('GAME_MENU_BUTTON_SETTING') end
        refreshAlertButtons()
    end)
    festiveButton:SetScript('OnClick', function()
        local settings = OldKraken.DB and OldKraken.DB.settings
        if type(settings) ~= 'table' then return end
        settings.festiveDecor = settings.festiveDecor == false
        if type(OldKraken.Fire) == 'function' then OldKraken:Fire('FESTIVE_DECOR_SETTING') end
        refreshAlertButtons()
    end)
    festiveButton:SetScript('OnEnter', function(self)
        if GameTooltip then
            GameTooltip:SetOwner(self, 'ANCHOR_RIGHT')
            GameTooltip:SetText(T('Святкове оформлення'))
            GameTooltip:AddLine(T('Показувати верхнє святкове оформлення: сніг, павутиння, гілки та стрічки.'), 1, 1, 1, true)
            GameTooltip:Show()
        end
    end)
    festiveButton:SetScript('OnLeave', function() if GameTooltip then GameTooltip:Hide() end end)
    previewButton:SetScript('OnClick', function()
        local kind = previewKinds[previewIndex]
        previewIndex = previewIndex % #previewKinds + 1
        refreshAlertButtons()
        local finder = OldKraken.GroupFinder
        if finder and type(finder.PreviewAlert) == 'function' then finder:PreviewAlert(kind) end
    end)
    previewButton:SetScript('OnEnter', function(self)
        if GameTooltip then
            GameTooltip:SetOwner(self, 'ANCHOR_RIGHT')
            GameTooltip:SetText(T('Тест банера'))
            GameTooltip:AddLine(T('Кожен клік по черзі показує приклад банера: група -> заявка -> подія -> майстерня.'), 1, 1, 1, true)
            GameTooltip:Show()
        end
    end)
    previewButton:SetScript('OnLeave', function() if GameTooltip then GameTooltip:Hide() end end)
    resetPositionsButton:SetScript('OnClick', function()
        local finder = OldKraken.GroupFinder
        if finder and type(finder.ResetAlertPositions) == 'function' then finder:ResetAlertPositions()
        elseif OldKraken.DB and type(OldKraken.DB.settings) == 'table' then OldKraken.DB.settings.alertPositions = {} end
    end)
    local altsLabel = page:CreateFontString(nil, 'OVERLAY', 'GameFontNormal')
    altsLabel:SetPoint('TOPLEFT', page, 'TOPLEFT', 594, -64)
    if OldKraken.UIStyle.Font then OldKraken.UIStyle.Font(altsLabel, 15, true) end
    altsLabel:SetText(T('Персонажі акаунта'))

    local altsHint = page:CreateFontString(nil, 'OVERLAY', 'GameFontHighlightSmall')
    altsHint:SetPoint('TOPLEFT', page, 'TOPLEFT', 594, -88)
    altsHint:SetWidth(288)
    altsHint:SetJustifyH('LEFT')
    if OldKraken.UIStyle.Font then OldKraken.UIStyle.Font(altsHint, 12) end
    if colors and colors.mutedText then altsHint:SetTextColor(colors.mutedText[1], colors.mutedText[2], colors.mutedText[3]) end
    altsHint:SetText(T("Усі персонажі акаунта в гільдії автоматично зв'язані. Клікніть по персонажу, щоб обрати мейна:"))

    local altButtons = {}
    local altPage = 1
    local mutedColor = colors and colors.mutedText or {0.63, 0.67, 0.73}
    for i = 1, 6 do
        local btn = CreateFrame('Button', nil, page, 'UIPanelButtonTemplate')
        OldKraken.UIStyle.Button(btn, nil, {rounded = true})
        btn:SetSize(288, 28)
        btn:SetPoint('TOPLEFT', page, 'TOPLEFT', 594, -132 - (i - 1) * 34)
        btn:SetText('')

        local nameText = btn:CreateFontString(nil, 'OVERLAY', 'GameFontHighlightSmall')
        nameText:SetPoint('LEFT', btn, 'LEFT', 10, 0)
        nameText:SetWidth(180)
        nameText:SetJustifyH('LEFT')
        if OldKraken.UIStyle.Font then OldKraken.UIStyle.Font(nameText, 12, true) end
        btn.nameText = nameText

        local badgeText = btn:CreateFontString(nil, 'OVERLAY', 'GameFontHighlightSmall')
        badgeText:SetPoint('RIGHT', btn, 'RIGHT', -10, 0)
        badgeText:SetJustifyH('RIGHT')
        if OldKraken.UIStyle.Font then OldKraken.UIStyle.Font(badgeText, 11, true) end
        btn.badgeText = badgeText

        btn:SetScript('OnEnter', function(self)
            if not self.isMain then self.badgeText:SetTextColor(0.93, 0.94, 0.96) end
        end)
        btn:SetScript('OnLeave', function(self)
            if not self.isMain then self.badgeText:SetTextColor(mutedColor[1], mutedColor[2], mutedColor[3]) end
        end)
        btn:SetScript('OnClick', function(self)
            local alts = OldKraken.GuildRosterAlts
            if self.charName and alts and type(alts.SetMain) == 'function' then
                alts:SetMain(self.charName)
            end
        end)

        btn:Hide()
        altButtons[i] = btn
    end

    local altPrev = CreateFrame('Button', nil, page, 'UIPanelButtonTemplate')
    OldKraken.UIStyle.Button(altPrev, nil, {rounded = true})
    altPrev:SetSize(24, 20)
    altPrev:SetPoint('TOPRIGHT', page, 'TOPRIGHT', -92, -62)
    altPrev:SetText('<')
    altPrev:Hide()

    local altPageText = page:CreateFontString(nil, 'OVERLAY', 'GameFontHighlightSmall')
    altPageText:SetPoint('LEFT', altPrev, 'RIGHT', 6, 0)
    altPageText:SetWidth(28)
    altPageText:SetJustifyH('CENTER')
    if OldKraken.UIStyle.Font then OldKraken.UIStyle.Font(altPageText, 11) end
    altPageText:SetTextColor(mutedColor[1], mutedColor[2], mutedColor[3])
    altPageText:Hide()

    local altNext = CreateFrame('Button', nil, page, 'UIPanelButtonTemplate')
    OldKraken.UIStyle.Button(altNext, nil, {rounded = true})
    altNext:SetSize(24, 20)
    altNext:SetPoint('LEFT', altPageText, 'RIGHT', 6, 0)
    altNext:SetText('>')
    altNext:Hide()

    local altsEmpty = page:CreateFontString(nil, 'OVERLAY', 'GameFontHighlightSmall')
    altsEmpty:SetPoint('TOPLEFT', page, 'TOPLEFT', 594, -136)
    altsEmpty:SetWidth(288)
    altsEmpty:SetJustifyH('LEFT')
    if OldKraken.UIStyle.Font then OldKraken.UIStyle.Font(altsEmpty, 12) end
    if colors and colors.mutedText then altsEmpty:SetTextColor(colors.mutedText[1], colors.mutedText[2], colors.mutedText[3]) end
    altsEmpty:SetText(T('Немає даних'))
    altsEmpty:Hide()

    local function refreshMainDropdown()
        local alts = OldKraken.GuildRosterAlts
        local chars = (alts and type(alts.GetOwnCharacters) == 'function') and alts:GetOwnCharacters() or {}
        for i = 1, #altButtons do
            altButtons[i].charName = nil
            altButtons[i]:Hide()
        end
        if #chars == 0 then
            altsEmpty:Show()
            altPrev:Hide()
            altNext:Hide()
            altPageText:Hide()
            return
        end
        altsEmpty:Hide()
        local perPage = #altButtons
        local totalPages = math.max(1, math.ceil(#chars / perPage))
        altPage = math.min(totalPages, math.max(1, altPage))
        local offset = (altPage - 1) * perPage
        local showPager = totalPages > 1
        if type(altPrev.SetShown) == 'function' then altPrev:SetShown(showPager) end
        if type(altNext.SetShown) == 'function' then altNext:SetShown(showPager) end
        if type(altPageText.SetShown) == 'function' then altPageText:SetShown(showPager) end
        if showPager then
            altPageText:SetText(tostring(altPage) .. '/' .. tostring(totalPages))
            if type(altPrev.SetEnabled) == 'function' then altPrev:SetEnabled(altPage > 1) end
            if type(altNext.SetEnabled) == 'function' then altNext:SetEnabled(altPage < totalPages) end
        end

        local gold = colors and colors.brandGold or {0.88, 0.69, 0.32}
        for i = 1, math.min(perPage, #chars - offset) do
            local c = chars[offset + i]
            local btn = altButtons[i]
            btn.charName = c.name
            btn.isMain = c.isMain
            local lvlPrefix = (c.level and c.level > 0) and (tostring(c.level) .. ' ') or ''
            btn.nameText:SetText(lvlPrefix .. c.name)
            local cc = c.classFile and RAID_CLASS_COLORS and RAID_CLASS_COLORS[c.classFile]
            if cc then
                btn.nameText:SetTextColor(cc.r, cc.g, cc.b)
            else
                btn.nameText:SetTextColor(0.93, 0.94, 0.96)
            end
            btn.badgeText:SetText(c.isMain and T('Мейн') or T('Обрати мейном'))
            if c.isMain then
                btn.badgeText:SetTextColor(gold[1], gold[2], gold[3])
            else
                btn.badgeText:SetTextColor(mutedColor[1], mutedColor[2], mutedColor[3])
            end
            if OldKraken.UIStyle and OldKraken.UIStyle.ApplySelection then
                OldKraken.UIStyle.ApplySelection(btn, c.isMain)
            end
            btn:Show()
        end
    end

    altPrev:SetScript('OnClick', function()
        if altPage > 1 then
            altPage = altPage - 1
            refreshMainDropdown()
        end
    end)
    altNext:SetScript('OnClick', function()
        altPage = altPage + 1
        refreshMainDropdown()
    end)

    local discordPanel = CreateFrame('Frame', nil, page)
    discordPanel:SetSize(324, 170)
    discordPanel:SetPoint('TOPLEFT', page, 'TOPLEFT', 576, -376)
    if OldKraken.UIStyle and OldKraken.UIStyle.Panel then
        OldKraken.UIStyle.Panel(discordPanel, 0, 0, 324, 170)
    end

    local discordTitle = discordPanel:CreateFontString(nil, 'OVERLAY', 'GameFontNormal')
    discordTitle:SetPoint('TOPLEFT', discordPanel, 'TOPLEFT', 18, -14)
    if OldKraken.UIStyle.Font then OldKraken.UIStyle.Font(discordTitle, 15, true) end
    discordTitle:SetText(T('Discord гільдії'))

    local discordToggle
    if OldKraken.UIStyle and type(OldKraken.UIStyle.Toggle) == 'function' then
        discordToggle = OldKraken.UIStyle.Toggle(discordPanel, T('Показувати кнопку Discord'), 18, -42, 288)
    else
        discordToggle = CreateFrame('Button', nil, discordPanel, 'UIPanelButtonTemplate')
        OldKraken.UIStyle.Button(discordToggle, nil, {rounded = true})
        discordToggle:SetSize(288, 30)
        discordToggle:SetPoint('TOPLEFT', discordPanel, 'TOPLEFT', 18, -42)
        discordToggle:SetText(T('Показувати кнопку Discord'))
    end

    local discordHint = discordPanel:CreateFontString(nil, 'OVERLAY', 'GameFontHighlightSmall')
    discordHint:SetPoint('TOPLEFT', discordPanel, 'TOPLEFT', 18, -82)
    if OldKraken.UIStyle.Font then OldKraken.UIStyle.Font(discordHint, 12) end
    discordHint:SetTextColor(mutedColor[1], mutedColor[2], mutedColor[3])
    discordHint:SetText(T('Посилання (discord.gg/...)'))

    local discordInput = CreateFrame('EditBox', nil, discordPanel, 'InputBoxTemplate')
    OldKraken.UIStyle.Input(discordInput)
    discordInput:SetSize(288, 26)
    discordInput:SetPoint('TOPLEFT', discordPanel, 'TOPLEFT', 18, -100)
    discordInput:SetAutoFocus(false)
    if type(discordInput.SetMaxLetters) == 'function' then discordInput:SetMaxLetters(200) end
    if type(discordInput.SetTextInsets) == 'function' then discordInput:SetTextInsets(8, 8, 0, 0) end
    discordInput:SetScript('OnEscapePressed', function(self)
        if type(self.ClearFocus) == 'function' then self:ClearFocus() end
    end)

    local discordSave = CreateFrame('Button', nil, discordPanel, 'UIPanelButtonTemplate')
    OldKraken.UIStyle.Button(discordSave, nil, {rounded = true})
    discordSave:SetSize(116, 28)
    discordSave:SetPoint('TOPLEFT', discordPanel, 'TOPLEFT', 18, -132)
    discordSave:SetText(T('Зберегти'))

    local discordStatus = discordPanel:CreateFontString(nil, 'OVERLAY', 'GameFontHighlightSmall')
    discordStatus:SetPoint('LEFT', discordSave, 'RIGHT', 10, 0)
    discordStatus:SetWidth(164)
    discordStatus:SetJustifyH('LEFT')
    if OldKraken.UIStyle.Font then OldKraken.UIStyle.Font(discordStatus, 11) end

    local discordEnabledDraft = false
    local discordDirty = false
    local discordStatusToken = 0

    local function setDiscordStatus(msg, isError, autoClear)
        discordStatusToken = discordStatusToken + 1
        local token = discordStatusToken
        if isError then
            discordStatus:SetTextColor(1, 0.35, 0.35)
        elseif msg and msg ~= '' and autoClear then
            discordStatus:SetTextColor(0.41, 0.86, 0.55)
        else
            discordStatus:SetTextColor(mutedColor[1], mutedColor[2], mutedColor[3])
        end
        discordStatus:SetText(msg or '')
        if autoClear and msg and msg ~= '' and C_Timer and type(C_Timer.After) == 'function' then
            C_Timer.After(1, function()
                if discordStatusToken == token and not discordDirty then
                    local comm = OldKraken.Communication
                    local cfg = comm and type(comm.GetGuildDiscordConfig) == 'function' and comm:GetGuildDiscordConfig()
                    if cfg and cfg.enabled and (cfg.url or '') == '' then
                        discordStatus:SetTextColor(mutedColor[1], mutedColor[2], mutedColor[3])
                        discordStatus:SetText(T("Вставте посилання, щоб кнопка з'явилась"))
                    else
                        discordStatus:SetText('')
                    end
                end
            end)
        end
    end

    local function updateDiscordSaveButton()
        if type(discordSave.SetEnabled) == 'function' then
            discordSave:SetEnabled(discordDirty)
        end
        if type(discordSave.SetAlpha) == 'function' then
            discordSave:SetAlpha(discordDirty and 1 or 0.45)
        end
        if OldKraken.UIStyle and OldKraken.UIStyle.ApplySelection then
            OldKraken.UIStyle.ApplySelection(discordSave, discordDirty)
        end
    end

    local function syncDiscordDirty()
        local comm = OldKraken.Communication
        local cfg = comm and type(comm.GetGuildDiscordConfig) == 'function' and comm:GetGuildDiscordConfig() or { enabled = false, url = '' }
        local rawUrl = type(discordInput.GetText) == 'function' and discordInput:GetText() or ''
        local trimmedUrl = (rawUrl:gsub('^%s+', ''):gsub('%s+$', ''))
        discordDirty = trimmedUrl ~= (cfg.url or '')
        updateDiscordSaveButton()
        if discordDirty then
            setDiscordStatus(T('Є незбережені зміни'), false, false)
        elseif discordEnabledDraft and (cfg.url or '') == '' then
            setDiscordStatus(T("Вставте посилання, щоб кнопка з'явилась"), false, false)
        else
            setDiscordStatus('', false, false)
        end
    end

    local function refreshDiscordSettings(fromEvent)
        local comm = OldKraken.Communication
        local canEdit = comm and type(comm.CanEditGuildDiscord) == 'function' and comm:CanEditGuildDiscord() == true
        if type(discordPanel.SetShown) == 'function' then
            discordPanel:SetShown(canEdit)
        elseif canEdit then
            discordPanel:Show()
        else
            discordPanel:Hide()
        end
        if not canEdit then return end
        if fromEvent and discordDirty then return end
        local cfg = type(comm.GetGuildDiscordConfig) == 'function' and comm:GetGuildDiscordConfig() or { enabled = false, url = '' }
        discordEnabledDraft = cfg.enabled == true
        setToggle(discordToggle, T('Показувати кнопку Discord'), discordEnabledDraft)
        discordInput:SetText(cfg.url or '')
        discordDirty = false
        updateDiscordSaveButton()
        if not fromEvent then
            if discordEnabledDraft and (cfg.url or '') == '' then
                setDiscordStatus(T("Вставте посилання, щоб кнопка з'явилась"), false, false)
            else
                setDiscordStatus('', false, false)
            end
        end
    end

    local function saveDiscordSettings()
        local comm = OldKraken.Communication
        if not (comm and type(comm.SetGuildDiscordConfig) == 'function') then return end
        local rawUrl = type(discordInput.GetText) == 'function' and discordInput:GetText() or ''
        local ok, resultOrErr = comm:SetGuildDiscordConfig(discordEnabledDraft, rawUrl, true)
        if ok then
            if type(discordInput.ClearFocus) == 'function' then discordInput:ClearFocus() end
            discordInput:SetText((resultOrErr and resultOrErr.url) or '')
            discordDirty = false
            updateDiscordSaveButton()
            setDiscordStatus(T('Збережено'), false, true)
        else
            setDiscordStatus(T('Невірне посилання на Discord'), true, false)
        end
    end

    discordToggle:SetScript('OnClick', function()
        discordEnabledDraft = not discordEnabledDraft
        setToggle(discordToggle, T('Показувати кнопку Discord'), discordEnabledDraft)
        local comm = OldKraken.Communication
        if comm and type(comm.SetGuildDiscordConfig) == 'function' then
            local rawUrl = type(discordInput.GetText) == 'function' and discordInput:GetText() or ''
            local ok, resultOrErr = comm:SetGuildDiscordConfig(discordEnabledDraft, rawUrl, true)
            if ok then
                discordInput:SetText((resultOrErr and resultOrErr.url) or '')
                discordDirty = false
                updateDiscordSaveButton()
                if discordEnabledDraft and ((resultOrErr and resultOrErr.url) or '') == '' then
                    setDiscordStatus(T("Вставте посилання, щоб кнопка з'явилась"), false, false)
                else
                    setDiscordStatus(T('Збережено'), false, true)
                end
            else
                setDiscordStatus(T('Невірне посилання на Discord'), true, false)
            end
        end
    end)
    discordInput:SetScript('OnTextChanged', function(_, isUserInput)
        if isUserInput == false then return end
        syncDiscordDirty()
    end)
    discordSave:SetScript('OnClick', saveDiscordSettings)
    discordInput:SetScript('OnEnterPressed', saveDiscordSettings)

    if type(OldKraken.On) == 'function' then
        OldKraken:On('GUILD_ROSTER_ALTS_UPDATED', refreshMainDropdown)
        OldKraken:On('GROUP_FINDER_ALERT_SETTING', refreshAlertButtons)
        OldKraken:On('GUILD_EVENTS_ALERT_SETTING', refreshAlertButtons)
        OldKraken:On('WORKSHOP_ALERT_SETTING', refreshAlertButtons)
        OldKraken:On('MINIMAP_BUTTON_SETTING', refreshAlertButtons)
        OldKraken:On('ITEM_LINK_LOCALE_SETTING', refreshAlertButtons)
        OldKraken:On('VERSION_STATUS_CHANGED', refreshAlertButtons)
        OldKraken:On('VERSION_SETTING_CHANGED', refreshAlertButtons)
        OldKraken:On('GUILD_DISCORD_CHANGED', function() refreshDiscordSettings(true) end)
    end

    local active = OldKraken.GetLanguage()
    local selected = active
    local function selectLanguage(language)
        selected = language
        ukrainian:SetEnabled(language ~= 'ukUA')
        english:SetEnabled(language ~= 'enUS')
        local canApply = language ~= active and type(ReloadUI) == 'function'
        apply:SetEnabled(canApply)
        if apply.SetAlpha then apply:SetAlpha(canApply and 1 or 0.45) end
        if OldKraken.UIStyle and OldKraken.UIStyle.ApplySelection then
            OldKraken.UIStyle.ApplySelection(ukrainian, language == 'ukUA')
            OldKraken.UIStyle.ApplySelection(english, language == 'enUS')
            OldKraken.UIStyle.ApplySelection(apply, canApply)
        end
    end
    ukrainian:SetScript('OnClick', function() selectLanguage('ukUA') end)
    english:SetScript('OnClick', function() selectLanguage('enUS') end)
    apply:SetScript('OnClick', function()
        local settings = OldKraken.DB and OldKraken.DB.settings
        if type(settings) ~= 'table' or selected == active or type(ReloadUI) ~= 'function' then return end
        settings.language = selected
        ReloadUI()
    end)
    page:SetScript('OnShow', function() selectLanguage(active); refreshSmartButton(); refreshAlertButtons(); refreshMainDropdown(); refreshDiscordSettings(false) end)
    selectLanguage(active)
    refreshSmartButton()
    refreshAlertButtons()
    refreshMainDropdown()
    refreshDiscordSettings(false)
    return page
end

local function createHelp(parent)
    local page = CreateFrame('Frame', nil, parent)
    page:SetSize(PAGE_WIDTH, PAGE_HEIGHT)

    local subtitle = page:CreateFontString(nil, 'OVERLAY', 'GameFontHighlightSmall')
    if OldKraken.UIStyle.Font then OldKraken.UIStyle.Font(subtitle, 13) end
    subtitle:SetPoint('TOPLEFT', page, 'TOPLEFT', 0, -48)
    subtitle:SetTextColor(colors.mutedText[1], colors.mutedText[2], colors.mutedText[3])
    subtitle:SetText(T('Команди чату, гарячі клавіші та інформація про версію аддона'))

    local cmdCard = CreateFrame('Frame', nil, page)
    cmdCard:SetSize(438, 300)
    cmdCard:SetPoint('TOPLEFT', page, 'TOPLEFT', 0, -76)
    OldKraken.UIStyle.Panel(cmdCard, 0, 0, 438, 300)
    local cmdTitle = cmdCard:CreateFontString(nil, 'OVERLAY', 'GameFontNormal')
    if OldKraken.UIStyle.Font then OldKraken.UIStyle.Font(cmdTitle, 15, true) end
    cmdTitle:SetPoint('TOPLEFT', cmdCard, 'TOPLEFT', 18, -16)
    cmdTitle:SetTextColor(colors.brandGold[1], colors.brandGold[2], colors.brandGold[3])
    cmdTitle:SetText(T('Команди /okr'))

    local commands = {
        '/okr — ' .. T('відкрити Ростер гільдії'),
        '/okr chat — ' .. T('відкрити Чат гільдії'),
        '/okr chat clear — ' .. T('очистити локальну історію чату'),
        '/okr groups — ' .. T('відкрити Пошук групи'),
        '/okr events — ' .. T('відкрити Івенти гільдії'),
        '/okr workshop — ' .. T('відкрити Майстерню'),
        '/okr statics — ' .. T('відкрити Статики гільдії'),
        '/okr rot [event|static] — ' .. T('ротація рейду по босах (остання, подія або статик)'),
        '/okr cd — ' .. T('показати або сховати кулдауни рейду'),
        '/okr new — ' .. T('відкрити вікно «Що нового»'),
        '/okr refresh — ' .. T('оновити дані ростера'),
    }
    local cmdBody = cmdCard:CreateFontString(nil, 'OVERLAY', 'GameFontHighlight')
    if OldKraken.UIStyle.Font then OldKraken.UIStyle.Font(cmdBody, 13) end
    cmdBody:SetPoint('TOPLEFT', cmdTitle, 'BOTTOMLEFT', 0, -12)
    cmdBody:SetWidth(402)
    cmdBody:SetJustifyH('LEFT')
    if cmdBody.SetSpacing then cmdBody:SetSpacing(5) end
    cmdBody:SetText(table.concat(commands, '\n'))

    local bindCard = CreateFrame('Frame', nil, page)
    bindCard:SetSize(438, 300)
    bindCard:SetPoint('TOPLEFT', page, 'TOPLEFT', 456, -76)
    OldKraken.UIStyle.Panel(bindCard, 0, 0, 438, 300)
    local bindTitle = bindCard:CreateFontString(nil, 'OVERLAY', 'GameFontNormal')
    if OldKraken.UIStyle.Font then OldKraken.UIStyle.Font(bindTitle, 15, true) end
    bindTitle:SetPoint('TOPLEFT', bindCard, 'TOPLEFT', 18, -16)
    bindTitle:SetTextColor(colors.brandGold[1], colors.brandGold[2], colors.brandGold[3])
    bindTitle:SetText(T('Гарячі клавіші та підказки'))

    local bindBody = bindCard:CreateFontString(nil, 'OVERLAY', 'GameFontHighlight')
    if OldKraken.UIStyle.Font then OldKraken.UIStyle.Font(bindBody, 13) end
    bindBody:SetPoint('TOPLEFT', bindTitle, 'BOTTOMLEFT', 0, -12)
    bindBody:SetWidth(402)
    bindBody:SetJustifyH('LEFT')
    if bindBody.SetSpacing then bindBody:SetSpacing(5) end
    bindBody:SetText(
        T('У стандартному меню «Призначення клавіш» -> Old Kraken можна задати окремі клавіші (наприклад, J) для відкриття Чату гільдії або всього вікна аддона.')
        .. '\n\n' .. T('Ctrl + коліщатко миші над вікном — зміна масштабу (85%–140%).')
        .. '\n\n' .. T('Версія: ') .. tostring(OldKraken.version or '')
    )

    local whatsNewBtn = CreateFrame('Button', nil, bindCard, 'UIPanelButtonTemplate')
    OldKraken.UIStyle.Button(whatsNewBtn, nil, {rounded = true})
    whatsNewBtn:SetSize(190, 32)
    whatsNewBtn:SetPoint('BOTTOMLEFT', bindCard, 'BOTTOMLEFT', 18, 18)
    whatsNewBtn:SetText(T('Що нового'))
    whatsNewBtn:SetScript('OnClick', function()
        if OldKraken.WhatsNew and OldKraken.WhatsNew.Show then OldKraken.WhatsNew:Show(true) end
    end)

    return page
end

if OldKraken.GetLanguage then
    OldKraken:On('INITIALIZED', function()
        Hub:RegisterPage('settings', 'Налаштування', '', createSettings, {placement = 'bottom', icon = 'IconGear.tga'})
        Hub:RegisterPage('help', 'Довідка', '?', createHelp, {placement = 'bottom'})
    end)
end
