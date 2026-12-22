local T = OldKraken.Translate or function(text) return text end
local function chatInfo(msg)
    if OldKraken.Print then OldKraken:Print(msg) else print('|cff2ec4b6Old Kraken|r: ' .. tostring(msg or ''):gsub('^|c%x%x%x%x%x%x%x%xOld Kraken|r:%s*', ''):gsub('^Old Kraken:%s*', '')) end
end
local function chatError(msg)
    if OldKraken.PrintError then OldKraken:PrintError(msg) else print('|cffff5555Old Kraken|r: ' .. tostring(msg or ''):gsub('^|c%x%x%x%x%x%x%x%xOld Kraken|r:%s*', ''):gsub('^Old Kraken:%s*', '')) end
end
local ADDON_NAME = ...

local Roster = {}
OldKraken.GuildRoster = Roster

local ROW_HEIGHT = 40
local CONTENT_WIDTH = 874
local rosterFrame
local rowFrames = {}
local rosterData = {}
local filteredData = {}
local pendingLoad, pendingRender, refreshElapsed = false, false, 0
local drawing = false

local CLASS_ORDER = {
    "DRUID", "HUNTER", "MAGE", "PALADIN", "PRIEST",
    "ROGUE", "SHAMAN", "WARLOCK", "WARRIOR",
}

local CLASS_NAMES = {
    DRUID = "Druid",
    HUNTER = "Hunter",
    MAGE = "Mage",
    PALADIN = "Paladin",
    PRIEST = "Priest",
    ROGUE = "Rogue",
    SHAMAN = "Shaman",
    WARLOCK = "Warlock",
    WARRIOR = "Warrior",
}

local STATUS_LABELS = {
    all = "усі",
    online = "онлайн",
    offline = "офлайн",
}

local ADDON_LABELS = {
    all = "Аддон: усі",
    yes = "Аддон: є",
    unknown = "Аддон: не виявлено",
}

local SORT_LABELS = {
    name = "Ім'я",
    level = "Рівень",
    class = "Клас",
    rank = "Ранг",
    zone = "Локація",
    lastOnline = "Останній вхід",
}

local INACTIVITY_OPTIONS = {
    { "all", "Усі" },
    { "30", "Понад 30 днів" },
    { "60", "Понад 60 днів" },
    { "90", "Понад 90 днів" },
    { "180", "Понад 180 днів" },
}

local settings
local addonFilter = 'all'
local rankFilter = 'all'
local minLevelFilter = nil
local maxLevelFilter = nil
local inactivityFilter = 'all'
local scanComplete = false
local scanTotal = 0
local statsScope = 'all'
local statsDirty = true
local statsDrilldown = nil
local statsPanel

local LEVEL_BUCKETS = {
    { key = '60', label = '60', min = 60, max = 60 },
    { key = '50-59', label = '50–59', min = 50, max = 59 },
    { key = '40-49', label = '40–49', min = 40, max = 49 },
    { key = '30-39', label = '30–39', min = 30, max = 39 },
    { key = '20-29', label = '20–29', min = 20, max = 29 },
    { key = '10-19', label = '10–19', min = 10, max = 19 },
    { key = '1-9', label = '1–9', min = 1, max = 9 },
}

local function matchesInactivityFilter(duration, thresholdKey)
    if not thresholdKey or thresholdKey == 'all' then return true end
    if type(duration) ~= 'table' then return false end
    local y = tonumber(duration.years) or 0
    local m = tonumber(duration.months) or 0
    local d = tonumber(duration.days) or 0
    if y > 0 then return true end
    if thresholdKey == '30' then
        return m >= 1 or d >= 30
    elseif thresholdKey == '60' then
        return m >= 2
    elseif thresholdKey == '90' then
        return m >= 3
    elseif thresholdKey == '180' then
        return m >= 6
    end
    return true
end

local function InactivityFilterLabel(value)
    for _, entry in ipairs(INACTIVITY_OPTIONS) do
        if entry[1] == value then return T(entry[2]) end
    end
    return T("Усі")
end

local function SortModeLabel()
    if settings and settings.sort == "lastOnline" then
        return settings.ascending and T("Останній вхід (найновіші)") or T("Останній вхід (найдавніші)")
    end
    return T("За колонкою")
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
    if type(text) ~= 'string' or text == '' then return '' end
    local lowered = string.lower(text)
    if not string.find(lowered, '[\208\209\210]') then return lowered end
    return (string.gsub(lowered, '[\208\209\210][\128-\191]', CYR_LOWER))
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

local function HasAddon(name)
    local comm = OldKraken.Communication
    return comm and comm.HasRosterAddon and comm:HasRosterAddon(name)
end

local function GetAddonVersion(name)
    local comm = OldKraken.Communication
    return comm and comm.GetRosterVersion and comm:GetRosterVersion(name) or nil
end

local function IsAlphaVersionFilterEnabled()
    local v = OldKraken and OldKraken.version
    return type(v) == 'string' and v:lower():find('alpha', 1, true) ~= nil
end

local function AddonFilterLabel(value)
    if ADDON_LABELS[value] then
        return T(ADDON_LABELS[value])
    end
    if IsAlphaVersionFilterEnabled() and type(value) == 'string' and value:sub(1, 4) == 'ver:' then
        return T('Версія: ') .. value:sub(5)
    end
    return T(ADDON_LABELS.all)
end

local function CollectAddonVersions()
    local counts, list = {}, {}
    for _, member in ipairs(rosterData) do
        local version = GetAddonVersion(member.name)
        if type(version) == 'string' and version ~= '' then
            if not counts[version] then
                counts[version] = 0
                list[#list + 1] = version
            end
            counts[version] = counts[version] + 1
        end
    end
    local comm = OldKraken.Communication
    local compare = comm and comm.CompareVersions
    local valid = {}
    if compare then
        for _, v in ipairs(list) do
            valid[v] = compare(comm, v, v) == 0
        end
    end
    table.sort(list, function(a, b)
        local aValid, bValid = valid[a] == true, valid[b] == true
        if aValid ~= bValid then
            return aValid
        end
        if aValid then
            local cmp = compare(comm, a, b)
            if cmp == 1 or cmp == -1 then return cmp == 1 end
        end
        return a > b
    end)
    local result = {}
    for _, version in ipairs(list) do
        result[#result + 1] = {version = version, count = counts[version]}
    end
    return result
end

local copyFrame, memberMenu
local selectedProfileName, savedScrollOffset = nil, 0
local OpenMemberProfile, CloseMemberProfile, RenderMemberProfile

local function isSelfMember(memberName)
    if type(memberName) ~= 'string' or memberName == '' or type(UnitName) ~= 'function' then
        return false
    end
    local first, second = UnitName('player')
    if type(first) ~= 'string' or first == '' then return false end
    local full = (type(second) == 'string' and second ~= '') and (first .. ' ' .. second) or first
    if memberName == full then return true end
    local realm = type(GetRealmName) == 'function' and GetRealmName() or nil
    if type(realm) == 'string' and realm ~= '' then
        if memberName == (first .. '-' .. realm) or memberName == (full .. '-' .. realm) then
            return true
        end
    end
    return memberName == first and not memberName:find('-', 1, true)
end

local function getMaxRankIndex()
    if type(GuildControlGetNumRanks) == 'function' then
        local ok, count = pcall(GuildControlGetNumRanks)
        count = ok and tonumber(count) or 0
        if count > 0 then
            return math.max(7, math.floor(count) - 1)
        end
    end
    return 7
end

local function isValidRankIndex(rank)
    return type(rank) == 'number' and rank >= 0 and rank <= getMaxRankIndex() and math.floor(rank) == rank
end

local function hasNativeGuildRemove()
    return type(CanGuildRemove) == 'function' and CanGuildRemove() == true
end

local function getMyRankIndex()
    for i = 1, #rosterData do
        local m = rosterData[i]
        if m and isSelfMember(m.name) then
            if isValidRankIndex(m.rankIndex) then
                return m.rankIndex
            end
            return nil
        end
    end
    return nil
end

local function findRosterMemberByName(name)
    if type(name) ~= 'string' or name == '' then return nil end
    for i = 1, #rosterData do
        local m = rosterData[i]
        if m and m.name == name then
            return m
        end
    end
    return nil
end

function Roster:CanManageRoster()
    local myRank = getMyRankIndex()
    if not isValidRankIndex(myRank) then
        if type(GetNumGuildMembers) ~= 'function' or type(GetGuildRosterInfo) ~= 'function' then
            return false
        end
        local guildMemberCount = GetNumGuildMembers()
        local total = tonumber(guildMemberCount) or 0
        for index = 1, total do
            local name, _, rankIndex = GetGuildRosterInfo(index)
            if isSelfMember(name) then
                myRank = tonumber(rankIndex)
                break
            end
        end
    end
    return isValidRankIndex(myRank) and myRank <= 2
end

local function CanKickMember(member)
    if not hasNativeGuildRemove() then return false end
    if type(member) ~= 'table' or type(member.name) ~= 'string' or member.name == '' then return false end
    if isSelfMember(member.name) then return false end
    local targetRank = member.rankIndex
    if not isValidRankIndex(targetRank) or targetRank == 0 then return false end
    local myRank = getMyRankIndex()
    if not isValidRankIndex(myRank) or myRank > 2 then return false end
    return targetRank > myRank
end

function Roster:CanKickMember(member)
    return CanKickMember(member)
end

local function isWorkshopAvailable()
    local ws = OldKraken.Workshop
    if not ws or type(ws.GetMemberProfessions) ~= 'function' or not OldKraken.DB then
        return false
    end
    if type(ws.IsActive) == 'function' then
        return ws:IsActive() == true
    end
    if type(IsInGuild) == 'function' and IsInGuild() == false then
        return false
    end
    return true
end
local function CopyName(name)
    if not copyFrame then
        copyFrame = CreateFrame('Frame', 'OldKrakenCopyNameFrame', UIParent, 'BasicFrameTemplateWithInset')
        copyFrame:SetSize(400, 138); copyFrame:SetPoint('CENTER')
        OldKraken.UIStyle.Window(copyFrame)
        copyFrame:SetFrameStrata('FULLSCREEN_DIALOG'); copyFrame:SetFrameLevel(100)
        copyFrame:EnableMouse(true)
        table.insert(UISpecialFrames, 'OldKrakenCopyNameFrame')
        if copyFrame.TitleText then copyFrame.TitleText:SetText(T("Скопіювати ім'я — Ctrl+C")) end
        local edit = CreateFrame('EditBox', nil, copyFrame, 'InputBoxTemplate')
        OldKraken.UIStyle.Input(edit)
        edit:SetSize(350, 28); edit:SetPoint('TOPLEFT',copyFrame,'TOPLEFT',24,-67); edit:SetAutoFocus(false)
        edit:SetTextInsets(6,6,0,0)
        local hint=copyFrame:CreateFontString(nil,'OVERLAY','GameFontHighlight')
        hint:SetPoint('TOPLEFT',copyFrame,'TOPLEFT',20,-38)
        hint:SetText(T('Ім’я виділено: Ctrl+C — скопіювати, Esc — закрити'))
        edit:SetScript('OnEscapePressed', function() copyFrame:Hide() end)
        edit:SetScript('OnEnterPressed', function() copyFrame:Hide() end)
        edit:SetScript('OnEditFocusGained',function(self) self:HighlightText() end)
        edit:SetScript('OnMouseUp',function(self) self:SetFocus(); self:HighlightText() end)
        copyFrame:SetScript('OnHide',function() edit:ClearFocus() end)
        copyFrame.edit = edit
    end
    copyFrame:SetFrameStrata('FULLSCREEN_DIALOG')
    copyFrame:Show(); copyFrame.edit:SetText(name); copyFrame.edit:SetFocus(); copyFrame.edit:HighlightText()
    -- Dropdown cleanup may change focus after its action callback returns.
    if C_Timer and C_Timer.After then
        C_Timer.After(0,function()
            if copyFrame:IsShown() and copyFrame.edit:GetText()==name then
                copyFrame.edit:SetFocus(); copyFrame.edit:HighlightText()
            end
        end)
    end
end

local kickDialog, kickState

local MAX_SECURE_MACRO_BYTES = 255


local function isInCombatLockdown()
    return type(InCombatLockdown) == 'function' and InCombatLockdown() == true
end

local function clearKickConfirmAttributes(btn)
    if not btn or isInCombatLockdown() then return end
    if type(btn.SetAttribute) == 'function' then
        btn:SetAttribute('type', nil)
        btn:SetAttribute('macrotext', nil)
    end
end

local function buildKickMacroText(targetName)
    if type(targetName) ~= 'string' or targetName == '' then return nil end
    if targetName:find('[\r\n]') then return nil end
    local macro = '/gremove ' .. targetName
    if #macro > MAX_SECURE_MACRO_BYTES then return nil end
    return macro
end

local function resetKickState()
    kickState = nil
    clearKickConfirmAttributes(kickDialog and kickDialog.confirmButton)
end

local function collectKickableAlts(primaryMember)
    local result = {}
    if type(primaryMember) ~= 'table' or type(primaryMember.name) ~= 'string' or primaryMember.name == '' then
        return result
    end
    local altsMod = OldKraken.GuildRosterAlts
    if not altsMod or type(altsMod.GetMemberGroup) ~= 'function' then
        return result
    end
    local rosterLookup = {}
    for i = 1, #rosterData do
        local rm = rosterData[i]
        if rm and type(rm.name) == 'string' and rm.name ~= '' then
            local short = rm.name:match('^([^%-]+)') or rm.name
            rosterLookup[short] = rm
        end
    end
    local altGroup = altsMod:GetMemberGroup(primaryMember.name, rosterLookup)
    if type(altGroup) ~= 'table' or type(altGroup.members) ~= 'table' then
        return result
    end
    for i = 1, #altGroup.members do
        local altShort = altGroup.members[i]
        local rm = rosterLookup[altShort]
        if rm and rm.name ~= primaryMember.name and CanKickMember(rm) then
            result[#result + 1] = rm
        end
    end
    return result
end

local function renderKickDialog()
    if not kickDialog or not kickState then return end
    local colors = OldKraken.UIStyle and OldKraken.UIStyle.Colors or {}
    if kickDialog.altChecks then
        for i = 1, #kickDialog.altChecks do
            local cb = kickDialog.altChecks[i]
            cb:SetChecked(false)
            cb.altName = nil
            cb:Hide()
        end
    end

    local height = 138
    if kickState.step == 'primary' then
        kickDialog.promptText:SetText(string.format(T('Вигнати %s з гільдії?'), kickState.primaryName or ''))
        local altNames = kickState.altNames or {}
        if #altNames > 0 then
            kickDialog.altsHeader:Show()
            kickDialog.altsHint:Show()
            for i = 1, #altNames do
                local cb = kickDialog.altChecks[i]
                if not cb then
                    cb = CreateFrame('Button', nil, kickDialog)
                    cb:SetSize(360, 22)
                    local box = CreateFrame('Frame', nil, cb)
                    box:SetSize(16, 16)
                    box:SetPoint('LEFT', cb, 'LEFT', 0, 0)
                    if OldKraken.UIStyle and OldKraken.UIStyle.Panel then
                        OldKraken.UIStyle.Panel(box, 0, 0, 16, 16)
                    end
                    local tick = box:CreateTexture(nil, 'OVERLAY')
                    tick:SetSize(14, 14)
                    tick:SetPoint('CENTER', box, 'CENTER', 0, 0)
                    tick:SetTexture('Interface\\Buttons\\UI-CheckBox-Check')
                    if tick.SetVertexColor and colors.brandGold then
                        tick:SetVertexColor(colors.brandGold[1], colors.brandGold[2], colors.brandGold[3], 1)
                    end
                    tick:Hide()
                    local lbl = cb:CreateFontString(nil, 'OVERLAY', 'GameFontHighlightSmall')
                    lbl:SetPoint('LEFT', box, 'RIGHT', 8, 0)
                    lbl:SetJustifyH('LEFT')
                    if OldKraken.UIStyle and OldKraken.UIStyle.Font then
                        OldKraken.UIStyle.Font(lbl, 12)
                    end
                    cb.box = box
                    cb.tick = tick
                    cb.label = lbl
                    cb.checked = false
                    function cb:SetChecked(v)
                        self.checked = v == true
                        if self.tick then self.tick:SetShown(self.checked) end
                    end
                    function cb:GetChecked()
                        return self.checked == true
                    end
                    cb:SetScript('OnClick', function(self)
                        self:SetChecked(not self:GetChecked())
                    end)
                    kickDialog.altChecks[i] = cb
                end
                cb.altName = altNames[i]
                cb.label:SetText(altNames[i])
                cb:SetChecked(false)
                cb:ClearAllPoints()
                cb:SetPoint('TOPLEFT', kickDialog, 'TOPLEFT', 24, -84 - (i - 1) * 24)
                cb:Show()
            end
            height = 148 + #altNames * 24
        else
            kickDialog.altsHeader:Hide()
            kickDialog.altsHint:Hide()
        end
    elseif kickState.step == 'alt' then
        kickDialog.promptText:SetText(string.format(T('Підтвердити вигнання альта %s з гільдії?'), kickState.currentAltName or ''))
        kickDialog.altsHeader:Hide()
        kickDialog.altsHint:Hide()
    end

    kickDialog:SetSize(420, height)
end

local function ensureKickDialog()
    if kickDialog then return kickDialog end
    local colors = OldKraken.UIStyle and OldKraken.UIStyle.Colors or {}
    kickDialog = CreateFrame('Frame', 'OldKrakenKickMemberFrame', UIParent, 'BasicFrameTemplateWithInset')
    kickDialog:SetSize(420, 138)
    kickDialog:SetPoint('CENTER')
    if OldKraken.UIStyle and OldKraken.UIStyle.Window then
        OldKraken.UIStyle.Window(kickDialog)
    end
    kickDialog:SetFrameStrata('FULLSCREEN_DIALOG')
    kickDialog:SetFrameLevel(120)
    kickDialog:EnableMouse(true)
    table.insert(UISpecialFrames, 'OldKrakenKickMemberFrame')
    if kickDialog.TitleText then
        kickDialog.TitleText:SetText(T('Вигнання з гільдії'))
    end

    local promptText = kickDialog:CreateFontString(nil, 'OVERLAY', 'GameFontHighlight')
    promptText:SetPoint('TOPLEFT', kickDialog, 'TOPLEFT', 22, -38)
    promptText:SetWidth(376)
    promptText:SetJustifyH('LEFT')
    if OldKraken.UIStyle and OldKraken.UIStyle.Font then
        OldKraken.UIStyle.Font(promptText, 13, true)
    end
    kickDialog.promptText = promptText

    local altsHeader = kickDialog:CreateFontString(nil, 'OVERLAY', 'GameFontNormalSmall')
    altsHeader:SetPoint('TOPLEFT', kickDialog, 'TOPLEFT', 22, -64)
    altsHeader:SetWidth(376)
    altsHeader:SetJustifyH('LEFT')
    altsHeader:SetText(T("Синхронізовані альти (необов'язково):"))
    if OldKraken.UIStyle and OldKraken.UIStyle.Font then
        OldKraken.UIStyle.Font(altsHeader, 12, true)
    end
    if colors.brandGold then
        altsHeader:SetTextColor(colors.brandGold[1], colors.brandGold[2], colors.brandGold[3])
    end
    altsHeader:Hide()
    kickDialog.altsHeader = altsHeader

    local altsHint = kickDialog:CreateFontString(nil, 'OVERLAY', 'GameFontHighlightSmall')
    altsHint:SetPoint('BOTTOMLEFT', kickDialog, 'BOTTOMLEFT', 22, 46)
    altsHint:SetWidth(376)
    altsHint:SetJustifyH('LEFT')
    altsHint:SetText(T('Кожен обраний альт потребуватиме окремого підтвердження.'))
    if OldKraken.UIStyle and OldKraken.UIStyle.Font then
        OldKraken.UIStyle.Font(altsHint, 11)
    end
    if colors.mutedText then
        altsHint:SetTextColor(colors.mutedText[1], colors.mutedText[2], colors.mutedText[3])
    end
    altsHint:Hide()
    kickDialog.altsHint = altsHint

    kickDialog.altChecks = {}

    local confirmButton = CreateFrame('Button', nil, kickDialog, 'UIPanelButtonTemplate, SecureActionButtonTemplate')
    if OldKraken.UIStyle and OldKraken.UIStyle.Button then
        OldKraken.UIStyle.Button(confirmButton, 'danger', {rounded = true})
    end
    confirmButton:SetSize(130, 28)
    confirmButton:SetPoint('BOTTOMRIGHT', kickDialog, 'BOTTOMRIGHT', -154, 12)
    confirmButton:SetText(T('Підтвердити'))
    if type(confirmButton.RegisterForClicks) == 'function' then
        confirmButton:RegisterForClicks('LeftButtonUp')
    end
    -- SecureActionButton defaults to the user's ActionButtonUseKeyDown CVar.
    -- This button only registers LeftButtonUp, so force the secure action to run on release.
    confirmButton:SetAttribute('useOnKeyDown', false)
    clearKickConfirmAttributes(confirmButton)
    kickDialog.confirmButton = confirmButton

    local cancelButton = CreateFrame('Button', nil, kickDialog, 'UIPanelButtonTemplate')
    if OldKraken.UIStyle and OldKraken.UIStyle.Button then
        OldKraken.UIStyle.Button(cancelButton, nil, {rounded = true})
    end
    cancelButton:SetSize(130, 28)
    cancelButton:SetPoint('BOTTOMRIGHT', kickDialog, 'BOTTOMRIGHT', -18, 12)
    cancelButton:SetText(T('Скасувати'))
    kickDialog.cancelButton = cancelButton

    confirmButton:SetScript('PreClick', function(self)
        local state = kickState
        if not state then
            clearKickConfirmAttributes(self)
            kickDialog:Hide()
            return
        end
        state.armed = false
        state.armedAlts = nil
        if isInCombatLockdown() then
            return
        end

        local targetName
        local selectedAlts
        if state.step == 'primary' then
            selectedAlts = {}
            if kickDialog.altChecks then
                for i = 1, #(state.altNames or {}) do
                    local cb = kickDialog.altChecks[i]
                    if cb and cb:IsShown() and cb:GetChecked() and type(cb.altName) == 'string' and cb.altName ~= '' then
                        selectedAlts[#selectedAlts + 1] = cb.altName
                    end
                end
            end
            targetName = state.primaryName
        elseif state.step == 'alt' then
            targetName = state.currentAltName
        else
            clearKickConfirmAttributes(self)
            resetKickState()
            kickDialog:Hide()
            return
        end

        local currentTarget = findRosterMemberByName(targetName)
        if not currentTarget or not CanKickMember(currentTarget) then
            clearKickConfirmAttributes(self)
            resetKickState()
            kickDialog:Hide()
            return
        end

        local macro = buildKickMacroText(currentTarget.name)
        if not macro then
            clearKickConfirmAttributes(self)
            resetKickState()
            kickDialog:Hide()
            return
        end

        if type(self.SetAttribute) == 'function' then
            self:SetAttribute('type', 'macro')
            self:SetAttribute('macrotext', macro)
        end
        state.armed = true
        state.armedAlts = selectedAlts
    end)

    confirmButton:SetScript('PostClick', function(self)
        clearKickConfirmAttributes(self)
        local state = kickState
        if not state or not state.armed then
            resetKickState()
            kickDialog:Hide()
            return
        end
        state.armed = false

        if state.step == 'primary' then
            local selectedAlts = state.armedAlts or {}
            state.armedAlts = nil
            if #selectedAlts > 0 then
                local nextAlt = table.remove(selectedAlts, 1)
                kickState = {
                    step = 'alt',
                    currentAltName = nextAlt,
                    pendingAlts = selectedAlts,
                }
                renderKickDialog()
            else
                resetKickState()
                kickDialog:Hide()
            end
        elseif state.step == 'alt' then
            local remaining = state.pendingAlts or {}
            if #remaining > 0 then
                local nextAlt = table.remove(remaining, 1)
                kickState = {
                    step = 'alt',
                    currentAltName = nextAlt,
                    pendingAlts = remaining,
                }
                renderKickDialog()
            else
                resetKickState()
                kickDialog:Hide()
            end
        else
            resetKickState()
            kickDialog:Hide()
        end
    end)

    cancelButton:SetScript('OnClick', function()
        resetKickState()
        kickDialog:Hide()
    end)

    kickDialog:SetScript('OnHide', function()
        resetKickState()
    end)

    return kickDialog
end

local function OpenKickDialog(member)
    if not CanKickMember(member) then return end
    local alts = collectKickableAlts(member)
    local altNames = {}
    for i = 1, #alts do
        altNames[#altNames + 1] = alts[i].name
    end
    kickState = {
        step = 'primary',
        primaryName = member.name,
        altNames = altNames,
        pendingAlts = {},
    }
    ensureKickDialog()
    renderKickDialog()
    kickDialog:Show()
end

local rankDialog, rankState

local function hasNativeGuildRankPermission(direction)
    local cg = C_GuildInfo or {}
    local globalFn = direction == 'promote' and CanGuildPromote or CanGuildDemote
    local apiFn = direction == 'promote' and cg.CanGuildPromote or cg.CanGuildDemote
    if type(globalFn) == 'function' then
        local ok, allowed = pcall(globalFn)
        if ok then return allowed == true end
    end
    if type(apiFn) == 'function' then
        local ok, allowed = pcall(apiFn)
        if ok then return allowed == true end
    end
    return false
end

local function getGuildRankNames()
    local names = {}
    if type(GuildControlGetNumRanks) == 'function' and type(GuildControlGetRankName) == 'function' then
        local ok, count = pcall(GuildControlGetNumRanks)
        count = ok and tonumber(count) or 0
        for index = 1, count do
            local nameOk, name = pcall(GuildControlGetRankName, index)
            if nameOk and type(name) == 'string' and name ~= '' then
                names[index - 1] = name
            end
        end
    end
    for _, member in ipairs(rosterData) do
        if isValidRankIndex(member.rankIndex) and type(member.rank) == 'string' and member.rank ~= '' and not names[member.rankIndex] then
            names[member.rankIndex] = member.rank
        end
    end
    return names
end

local function CanChangeMemberRank(member, targetRank, myRankOverride)
    if type(member) ~= 'table' or type(member.name) ~= 'string' or member.name == '' then return false end
    if isSelfMember(member.name) then return false end
    if not isValidRankIndex(member.rankIndex) or not isValidRankIndex(targetRank) then return false end
    if member.rankIndex == targetRank then return false end
    local myRank = myRankOverride ~= nil and myRankOverride or getMyRankIndex()
    if not isValidRankIndex(myRank) or member.rankIndex <= myRank or targetRank <= myRank then return false end
    local direction = targetRank < member.rankIndex and 'promote' or 'demote'
    return hasNativeGuildRankPermission(direction)
end

function Roster:CanChangeMemberRank(member, targetRank)
    return CanChangeMemberRank(member, targetRank)
end

local function buildRankMacroText(targetName, currentRank, targetRank)
    if type(targetName) ~= 'string' or targetName == '' or targetName:find('[\r\n]') then return nil end
    if not isValidRankIndex(currentRank) or not isValidRankIndex(targetRank) or currentRank == targetRank then return nil end
    local command = targetRank < currentRank and '/gpromote ' or '/gdemote '
    local macro = command .. targetName
    if #macro > MAX_SECURE_MACRO_BYTES then return nil end
    return macro
end

local function getRankTargets(member)
    local result = {}
    local names = getGuildRankNames()
    for rankIndex = 0, getMaxRankIndex() do
        local name = names[rankIndex]
        if type(name) == 'string' and name ~= '' and CanChangeMemberRank(member, rankIndex)
            and buildRankMacroText(member.name, member.rankIndex, rankIndex) then
            result[#result + 1] = {index = rankIndex, name = name}
        end
    end
    return result
end

local function clearRankConfirmAttributes(button)
    if not button or isInCombatLockdown() then return end
    if type(button.SetAttribute) == 'function' then
        button:SetAttribute('type', nil)
        button:SetAttribute('macrotext', nil)
    end
end

local function resetRankState()
    rankState = nil
    clearRankConfirmAttributes(rankDialog and rankDialog.confirmButton)
end

local function formatRankName(names, rankIndex, fallback)
    if type(fallback) == 'string' and fallback ~= '' then return fallback end
    if type(names) == 'table' and type(names[rankIndex]) == 'string' and names[rankIndex] ~= '' then
        return names[rankIndex]
    end
    return tostring(rankIndex)
end

local function updateRankDialogStepText()
    if not rankDialog or not rankDialog.statusText or not rankState then return end
    if not rankState.targetRank or rankState.phase ~= 'ready' then return end
    local names = getGuildRankNames()
    local direction = rankState.targetRank < rankState.currentRank and -1 or 1
    local nextRank = rankState.currentRank + direction
    local currentLabel = formatRankName(names, rankState.currentRank, rankState.currentRankName)
    local nextLabel = formatRankName(names, nextRank)
    local targetLabel = formatRankName(names, rankState.targetRank)
    if nextRank == rankState.targetRank then
        rankDialog.statusText:SetText(string.format(T('Крок: %s -> %s'), currentLabel, nextLabel))
    else
        rankDialog.statusText:SetText(string.format(T('Крок: %s -> %s (ціль: %s)'), currentLabel, nextLabel, targetLabel))
    end
end

local function stopRankOperation(message)
    clearRankConfirmAttributes(rankDialog and rankDialog.confirmButton)
    if rankState then
        rankState.phase = 'stopped'
        rankState.armed = false
    end
    if rankDialog then
        if rankDialog.confirmButton then rankDialog.confirmButton:Disable() end
        if rankDialog.statusText and type(message) == 'string' then rankDialog.statusText:SetText(message) end
    end
    if type(message) == 'string' and message ~= '' then chatError(message) end
end

local MAX_RANK_CONFIRMATION_RETRIES = 5
local RANK_CONFIRMATION_RETRY_DELAY = 1

local function scheduleRankConfirmationRetry(state)
    if not state or state.retryScheduled then return end
    if not C_Timer or type(C_Timer.After) ~= 'function' then
        if (state.confirmationRetries or 0) >= MAX_RANK_CONFIRMATION_RETRIES then
            stopRankOperation(T('Не вдалося підтвердити зміну рангу після кількох оновлень ростера.'))
            return
        end
        state.confirmationRetries = (state.confirmationRetries or 0) + 1
        Roster:RequestUpdate()
        return
    end

    state.retryScheduled = true
    C_Timer.After(RANK_CONFIRMATION_RETRY_DELAY, function()
        if rankState ~= state or state.phase ~= 'waiting' then return end
        state.retryScheduled = false
        if (state.confirmationRetries or 0) >= MAX_RANK_CONFIRMATION_RETRIES then
            stopRankOperation(T('Не вдалося підтвердити зміну рангу після кількох оновлень ростера.'))
            return
        end
        state.confirmationRetries = (state.confirmationRetries or 0) + 1
        Roster:RequestUpdate()
        scheduleRankConfirmationRetry(state)
    end)
end

local function handleRankRosterUpdate()
    local state = rankState
    if not state or not rankDialog or not rankDialog:IsShown() then return end
    if state.phase == 'stopped' then return end

    local current = findRosterMemberByName(state.memberName)
    if not current then
        stopRankOperation(T('Персонаж зник зі складу гільдії.'))
        return
    end

    if state.phase == 'ready' then
        if current.rankIndex ~= state.currentRank then
            state.currentRank = current.rankIndex
            state.currentRankName = current.rank
            rankDialog.promptText:SetText(string.format(T('Поточний ранг: %s'), current.rank or '—'))
            stopRankOperation(T('Виявлено неочікувану зміну рангу. Операцію зупинено.'))
            return
        end
        if state.targetRank and not CanChangeMemberRank(current, state.targetRank) then
            stopRankOperation(T('Недостатньо прав для наступного кроку.'))
        end
        return
    end

    if state.phase ~= 'waiting' then return end

    if current.rankIndex == state.sentFromRank then
        -- GUILD_ROSTER_UPDATE can arrive while the roster API still exposes the old rank.
        -- Keep waiting; the bounded retry loop requests fresh roster data again.
        if rankDialog.statusText then
            rankDialog.statusText:SetText(T('Очікування оновлення ростера...'))
        end
        if not C_Timer or type(C_Timer.After) ~= 'function' then
            scheduleRankConfirmationRetry(state)
        end
        return
    end

    if current.rankIndex ~= state.expectedNextRank then
        state.currentRank = current.rankIndex
        state.currentRankName = current.rank
        rankDialog.promptText:SetText(string.format(T('Поточний ранг: %s'), current.rank or '—'))
        stopRankOperation(T('Виявлено неочікувану зміну рангу. Операцію зупинено.'))
        return
    end

    state.currentRank = current.rankIndex
    state.currentRankName = current.rank
    state.expectedDirection = nil
    state.expectedNextRank = nil
    state.sentFromRank = nil
    state.confirmationAttempts = 0
    state.retryScheduled = false
    state.armed = false

    if current.rankIndex == state.targetRank then
        local targetName = current.name
        local finalRank = formatRankName(getGuildRankNames(), current.rankIndex, current.rank)
        resetRankState()
        rankDialog:Hide()
        chatInfo(string.format(T('Ранг %s змінено на %s.'), targetName, finalRank))
        return
    end

    rankDialog.promptText:SetText(string.format(T('Поточний ранг: %s'), current.rank or '—'))
    if not CanChangeMemberRank(current, state.targetRank)
        or not buildRankMacroText(current.name, current.rankIndex, state.targetRank) then
        stopRankOperation(T('Недостатньо прав для наступного кроку.'))
        return
    end

    state.phase = 'ready'
    state.options = getRankTargets(current)
    updateRankDialogStepText()
    if rankDialog.confirmButton then rankDialog.confirmButton:Enable() end
end

local function ensureRankDialog()
    if rankDialog then return rankDialog end
    rankDialog = CreateFrame('Frame', 'OldKrakenRankChangeFrame', UIParent, 'BasicFrameTemplateWithInset')
    rankDialog:SetSize(430, 190)
    rankDialog:SetPoint('CENTER')
    if OldKraken.UIStyle and OldKraken.UIStyle.Window then OldKraken.UIStyle.Window(rankDialog) end
    rankDialog:SetFrameStrata('FULLSCREEN_DIALOG')
    rankDialog:SetFrameLevel(120)
    rankDialog:EnableMouse(true)
    table.insert(UISpecialFrames, 'OldKrakenRankChangeFrame')
    if rankDialog.TitleText then rankDialog.TitleText:SetText(T('Зміна рангу')) end

    local promptText = rankDialog:CreateFontString(nil, 'OVERLAY', 'GameFontHighlight')
    promptText:SetPoint('TOPLEFT', rankDialog, 'TOPLEFT', 22, -40)
    promptText:SetWidth(386)
    promptText:SetJustifyH('LEFT')
    if OldKraken.UIStyle and OldKraken.UIStyle.Font then OldKraken.UIStyle.Font(promptText, 13, true) end
    rankDialog.promptText = promptText

    local dropdown = CreateFrame('Frame', 'OldKrakenRankChangeDropdown', rankDialog, 'UIDropDownMenuTemplate')
    if OldKraken.UIStyle and OldKraken.UIStyle.Dropdown then OldKraken.UIStyle.Dropdown(dropdown, {rounded = true}) end
    dropdown:SetPoint('TOPLEFT', rankDialog, 'TOPLEFT', 12, -66)
    UIDropDownMenu_SetWidth(dropdown, 260)
    UIDropDownMenu_JustifyText(dropdown, 'LEFT')
    UIDropDownMenu_Initialize(dropdown, function(_, level)
        if level ~= 1 or not rankState or rankState.phase ~= 'ready' then return end
        for _, option in ipairs(rankState.options or {}) do
            local entry = option
            local info = UIDropDownMenu_CreateInfo()
            info.text = entry.name
            info.value = entry.index
            info.checked = rankState.targetRank == entry.index
            info.func = function()
                if not rankState or rankState.phase ~= 'ready' then return end
                rankState.targetRank = entry.index
                UIDropDownMenu_SetText(dropdown, entry.name)
                updateRankDialogStepText()
                if rankDialog.confirmButton then rankDialog.confirmButton:Enable() end
                if type(CloseDropDownMenus) == 'function' then CloseDropDownMenus() end
            end
            UIDropDownMenu_AddButton(info, level)
        end
    end)
    rankDialog.rankDropdown = dropdown
    UIDropDownMenu_SetText(dropdown, T('Оберіть новий ранг'))

    local statusText = rankDialog:CreateFontString(nil, 'OVERLAY', 'GameFontHighlightSmall')
    statusText:SetPoint('TOPLEFT', rankDialog, 'TOPLEFT', 22, -104)
    statusText:SetWidth(386)
    statusText:SetJustifyH('LEFT')
    if OldKraken.UIStyle and OldKraken.UIStyle.Font then OldKraken.UIStyle.Font(statusText, 12) end
    rankDialog.statusText = statusText

    local confirmButton = CreateFrame('Button', nil, rankDialog, 'UIPanelButtonTemplate, SecureActionButtonTemplate')
    if OldKraken.UIStyle and OldKraken.UIStyle.Button then OldKraken.UIStyle.Button(confirmButton, 'primary', {rounded = true}) end
    confirmButton:SetSize(130, 28)
    confirmButton:SetPoint('BOTTOMRIGHT', rankDialog, 'BOTTOMRIGHT', -154, 12)
    confirmButton:SetText(T('Підтвердити'))
    if type(confirmButton.RegisterForClicks) == 'function' then confirmButton:RegisterForClicks('LeftButtonUp') end
    confirmButton:SetAttribute('useOnKeyDown', false)
    clearRankConfirmAttributes(confirmButton)
    confirmButton:Disable()
    rankDialog.confirmButton = confirmButton

    local cancelButton = CreateFrame('Button', nil, rankDialog, 'UIPanelButtonTemplate')
    if OldKraken.UIStyle and OldKraken.UIStyle.Button then OldKraken.UIStyle.Button(cancelButton, nil, {rounded = true}) end
    cancelButton:SetSize(130, 28)
    cancelButton:SetPoint('BOTTOMRIGHT', rankDialog, 'BOTTOMRIGHT', -18, 12)
    cancelButton:SetText(T('Скасувати'))
    cancelButton:SetScript('OnClick', function()
        resetRankState()
        rankDialog:Hide()
    end)
    rankDialog.cancelButton = cancelButton

    confirmButton:SetScript('PreClick', function(self)
        local state = rankState
        if isInCombatLockdown() then
            return
        end
        if not state or state.phase ~= 'ready' or not state.targetRank then
            clearRankConfirmAttributes(self)
            if state then state.armed = false end
            return
        end
        state.armed = false
        local current = findRosterMemberByName(state.memberName)
        if not current or current.rankIndex ~= state.currentRank
            or not CanChangeMemberRank(current, state.targetRank) then
            stopRankOperation(T('Не вдалося підготувати зміну рангу.'))
            return
        end
        local direction = state.targetRank < current.rankIndex and -1 or 1
        local nextRank = current.rankIndex + direction
        local macro = buildRankMacroText(current.name, current.rankIndex, nextRank)
        if not macro then
            stopRankOperation(T('Не вдалося підготувати зміну рангу.'))
            return
        end
        self:SetAttribute('type', 'macro')
        self:SetAttribute('macrotext', macro)
        state.sentFromRank = current.rankIndex
        state.expectedDirection = direction
        state.expectedNextRank = nextRank
        state.confirmationAttempts = 0
        state.retryScheduled = false
        state.armed = true
    end)

    confirmButton:SetScript('PostClick', function(self)
        clearRankConfirmAttributes(self)
        local state = rankState
        if not state or not state.armed then
            return
        end
        state.armed = false
        state.phase = 'waiting'
        self:Disable()
        if rankDialog and rankDialog.statusText then
            rankDialog.statusText:SetText(T('Очікування оновлення ростера...'))
        end
        local waitingState = rankState
        if C_Timer and type(C_Timer.After) == 'function' then
            C_Timer.After(0.5, function()
                if rankState == waitingState and waitingState.phase == 'waiting' then
                    Roster:RequestUpdate()
                    scheduleRankConfirmationRetry(waitingState)
                end
            end)
        else
            Roster:RequestUpdate()
            scheduleRankConfirmationRetry(waitingState)
        end
    end)

    rankDialog:SetScript('OnHide', function() resetRankState() end)
    return rankDialog
end

local function OpenRankDialog(member)
    if isInCombatLockdown() then
        chatError(T('Не вдалося підготувати зміну рангу.'))
        return
    end
    local options = getRankTargets(member)
    if #options == 0 then return end
    rankState = {
        phase = 'ready',
        memberName = member.name,
        currentRank = member.rankIndex,
        currentRankName = member.rank,
        options = options,
        targetRank = nil,
        confirmationAttempts = 0,
        retryScheduled = false,
        armed = false,
    }
    ensureRankDialog()
    clearRankConfirmAttributes(rankDialog.confirmButton)
    rankDialog.promptText:SetText(string.format(T('Поточний ранг: %s'), member.rank or '—'))
    rankDialog.statusText:SetText('')
    UIDropDownMenu_SetText(rankDialog.rankDropdown, T('Оберіть новий ранг'))
    rankDialog.confirmButton:Disable()
    rankDialog:Show()
end

-- Task #52: wave-based mass rank change panel (officer-only)
local massRankPanel
local massRankState = {
    targetRank = nil,
    fromRank = 'all',
    roleFilter = 'all',
    search = '',
    sortKey = 'name',
    sortAscending = true,
    waveCap = 99,
    selected = {},
    snapshot = nil,
    wave = nil,
    waveNumber = 1,
    completedWaves = 0,
    confirmedSteps = 0,
    sentCommands = 0,
    unknownCount = 0,
    errorCount = 0,
    phase = 'idle',
    stopReason = nil,
    lastNotice = nil,
    confirmationRetries = 0,
    retryScheduled = false,
    armed = false,
    operationToken = 0,
    waveToken = 0,
}

local function recomputeMassRankCounts()
    local unknown, errors = 0, 0
    if massRankState.snapshot and massRankState.snapshot.targets then
        for _, rec in ipairs(massRankState.snapshot.targets) do
            if rec.status == 'unknown' then
                unknown = unknown + 1
            elseif rec.status == 'error' then
                errors = errors + 1
            end
        end
    end
    massRankState.unknownCount = unknown
    massRankState.errorCount = errors
end

local function resetMassRankOperation(clearSelection)
    massRankState.operationToken = massRankState.operationToken + 1
    massRankState.waveToken = massRankState.waveToken + 1
    massRankState.phase = 'idle'
    massRankState.stopReason = nil
    massRankState.lastNotice = nil
    massRankState.snapshot = nil
    massRankState.wave = nil
    massRankState.waveNumber = 1
    massRankState.completedWaves = 0
    massRankState.confirmedSteps = 0
    massRankState.sentCommands = 0
    massRankState.unknownCount = 0
    massRankState.errorCount = 0
    massRankState.confirmationRetries = 0
    massRankState.retryScheduled = false
    massRankState.armed = false
    if clearSelection then
        massRankState.selected = {}
    end
    if massRankPanel and massRankPanel.executeButton then
        clearRankConfirmAttributes(massRankPanel.executeButton)
    end
end

local function stripRealmName(name)
    if type(name) ~= 'string' or name == '' then return '' end
    return string.match(name, '^([^%-]+)') or name
end

local function buildRosterLookup()
    local lookup = {}
    for _, member in ipairs(rosterData) do
        local short = stripRealmName(member.name)
        if short ~= '' then lookup[short] = member end
    end
    return lookup
end

local function getMemberAltMeta(member, altLookup)
    local altsMod = OldKraken.GuildRosterAlts
    if not altsMod or type(altsMod.GetMemberGroup) ~= 'function' or not altLookup then
        return nil, nil, nil
    end
    local grp = altsMod:GetMemberGroup(member.name, altLookup)
    if not grp then return nil, nil, nil end
    local short = stripRealmName(member.name)
    if grp.main == short then
        return 'main', grp.main, grp.members
    end
    return 'alt', grp.main, grp.members
end

local function canMassModifyMember(member, targetRank, myRankOverride)
    if not isValidRankIndex(targetRank) then return false end
    return CanChangeMemberRank(member, targetRank, myRankOverride)
end

local function readLiveRosterSnapshot()
    if type(IsInGuild) == 'function' and not IsInGuild() then
        return nil, T('Персонаж не перебуває в гільдії.')
    end
    if type(GetNumGuildMembers) ~= 'function' or type(GetGuildRosterInfo) ~= 'function' then
        return nil, T('API ростера недоступний.')
    end
    local okCount, total = pcall(GetNumGuildMembers)
    total = okCount and tonumber(total) or 0
    if total <= 0 then
        return nil, T('Не вдалося отримати актуальний склад гільдії.')
    end
    local byName = {}
    local myRank = nil
    for index = 1, total do
        local okInfo, name, rankName, rankIndex = pcall(GetGuildRosterInfo, index)
        if not okInfo or type(name) ~= 'string' or name == '' then
            return nil, T('Отримано неповні дані ростера. Операцію зупинено.')
        end
        local parsedRank = tonumber(rankIndex)
        if not isValidRankIndex(parsedRank) then
            return nil, string.format(T('Некоректний ранг для %s.'), name)
        end
        byName[name] = {
            name = name,
            rank = rankName,
            rankIndex = parsedRank,
        }
        if isSelfMember(name) then
            myRank = parsedRank
        end
    end
    if not isValidRankIndex(myRank) then
        return nil, T('Не вдалося визначити ваш поточний ранг у гільдії.')
    end
    return { byName = byName, myRank = myRank, total = total }, nil
end

local function parseMassRankLevel(level)
    local n = tonumber(level)
    if not n or n ~= n or n == math.huge or n == -math.huge then return nil end
    local floored = math.floor(n)
    if floored <= 0 then return nil end
    return floored
end

local function getMassRankVisibleMembers(altLookup)
    local result = {}
    local q = string.lower((massRankState.search or ''):gsub('^%s+', ''):gsub('%s+$', ''))
    local fromRank = massRankState.fromRank
    local roleFilter = massRankState.roleFilter
    local sortByLevel = massRankState.sortKey == 'level'
    local needAltMeta = (q ~= '') or (roleFilter ~= 'all')
    if needAltMeta and not altLookup then
        altLookup = buildRosterLookup()
    end
    local snapshot = massRankState.snapshot
    local activeTarget = snapshot and snapshot.targetRank or massRankState.targetRank
    local myRank = getMyRankIndex()
    local myRankArg = myRank ~= nil and myRank or false
    local seenNames = {}
    local function considerMember(member)
        seenNames[member.name] = true
        local snapRec = snapshot and snapshot.byName[member.name] or nil
        local st = snapRec and snapRec.status or nil
        local isPinned = (snapRec ~= nil) or (massRankState.selected[member.name] == true)
        local pass = true
        if not isPinned and not canMassModifyMember(member, activeTarget, myRankArg) then
            pass = false
        end
        if pass and not isPinned and fromRank ~= 'all' and member.rankIndex ~= tonumber(fromRank) then
            pass = false
        end
        local role, mainName, groupMembers
        local altResolved = false
        if pass and needAltMeta then
            role, mainName, groupMembers = getMemberAltMeta(member, altLookup)
            altResolved = true
            if q ~= '' then
                local nameLow = string.lower(member.name or '')
                local mainLow = string.lower(mainName or '')
                if not string.find(nameLow, q, 1, true) and not string.find(mainLow, q, 1, true) then
                    pass = false
                end
            end
            if pass then
                if roleFilter == 'alt' and role ~= 'alt' then
                    pass = false
                elseif roleFilter == 'main' and role ~= 'main' then
                    pass = false
                elseif roleFilter == 'none' and role ~= nil then
                    pass = false
                end
            end
        end
        if pass then
            result[#result + 1] = {
                member = member,
                role = role,
                mainName = mainName,
                groupMembers = groupMembers,
                altMetaResolved = altResolved,
                isPinned = isPinned or st == 'confirmed',
                sortLevel = sortByLevel and parseMassRankLevel(member.level) or nil,
            }
        end
    end
    for _, member in ipairs(rosterData) do
        considerMember(member)
    end
    if snapshot and snapshot.targets then
        for _, rec in ipairs(snapshot.targets) do
            if not seenNames[rec.name] then
                considerMember({
                    name = rec.name,
                    rankIndex = rec.currentExpectedRank,
                    rank = nil,
                })
            end
        end
    end
    if sortByLevel then
        local asc = massRankState.sortAscending == true
        table.sort(result, function(a, b)
            local al, bl = a.sortLevel, b.sortLevel
            if (al ~= nil) ~= (bl ~= nil) then
                return al ~= nil
            end
            if al ~= nil and al ~= bl then
                if asc then return al < bl end
                return al > bl
            end
            return (a.member.name or '') < (b.member.name or '')
        end)
    else
        table.sort(result, function(a, b)
            if a.isPinned ~= b.isPinned then return a.isPinned == true end
            return (a.member.name or '') < (b.member.name or '')
        end)
    end
    return result
end

local function buildNextMassRankWave(liveRoster)
    local snapshot = massRankState.snapshot
    local wave = {}
    local lines = {}
    local bytes = 0
    local cap = tonumber(massRankState.waveCap) or 99

    if snapshot then
        for _, rec in ipairs(snapshot.targets) do
            if rec.status == 'pending' then
                local liveMember = liveRoster and liveRoster.byName[rec.name] or nil
                local curRank = liveMember and liveMember.rankIndex or rec.currentExpectedRank
                local dir = rec.targetRank < curRank and -1 or 1
                local nextRank = curRank + dir
                local line = buildRankMacroText(rec.name, curRank, nextRank)
                if not line then
                    return nil, nil, 0, string.format(T('Команда для %s перевищує ліміт 255 байтів.'), rec.name)
                end
                local added = (#lines > 0 and 1 or 0) + #line
                if bytes + added <= MAX_SECURE_MACRO_BYTES and #wave < cap then
                    bytes = bytes + added
                    lines[#lines + 1] = line
                    wave[#wave + 1] = {
                        name = rec.name,
                        sentFromRank = curRank,
                        expectedNextRank = nextRank,
                        line = line,
                    }
                else
                    break
                end
            end
        end
        return wave, table.concat(lines, '\n'), bytes, nil
    end

    local targetRank = massRankState.targetRank
    if not isValidRankIndex(targetRank) then return {}, '', 0, nil end
    local myRank = getMyRankIndex()
    local myRankArg = myRank ~= nil and myRank or false
    local ordered = {}
    for _, member in ipairs(rosterData) do
        if massRankState.selected[member.name] and canMassModifyMember(member, targetRank, myRankArg) then
            ordered[#ordered + 1] = member
        end
    end
    table.sort(ordered, function(a, b) return (a.name or '') < (b.name or '') end)

    for _, member in ipairs(ordered) do
        local dir = targetRank < member.rankIndex and -1 or 1
        local nextRank = member.rankIndex + dir
        local line = buildRankMacroText(member.name, member.rankIndex, nextRank)
        if line then
            local added = (#lines > 0 and 1 or 0) + #line
            if bytes + added <= MAX_SECURE_MACRO_BYTES and #wave < cap then
                bytes = bytes + added
                lines[#lines + 1] = line
                wave[#wave + 1] = {
                    name = member.name,
                    sentFromRank = member.rankIndex,
                    expectedNextRank = nextRank,
                    line = line,
                }
            else
                break
            end
        end
    end
    return wave, table.concat(lines, '\n'), bytes, nil
end

local function createMassRankSnapshotFromLive(live)
    local targetRank = massRankState.targetRank
    if not isValidRankIndex(targetRank) then return nil end
    local orderedLive = {}
    for name, isSel in pairs(massRankState.selected) do
        if isSel == true then
            local liveMember = live.byName[name]
            if liveMember and canMassModifyMember(liveMember, targetRank, live.myRank) then
                orderedLive[#orderedLive + 1] = liveMember
            elseif not liveMember then
                orderedLive[#orderedLive + 1] = { name = name, rankIndex = nil, missing = true }
            else
                orderedLive[#orderedLive + 1] = { name = name, rankIndex = liveMember.rankIndex, ineligible = true }
            end
        end
    end
    table.sort(orderedLive, function(a, b) return (a.name or '') < (b.name or '') end)
    if #orderedLive == 0 then return nil end
    local targets = {}
    local byName = {}
    for _, item in ipairs(orderedLive) do
        local cur = item.rankIndex
        local rec = {
            name = item.name,
            initialRank = cur,
            currentExpectedRank = cur,
            targetRank = targetRank,
            status = 'pending',
            stepsDone = 0,
            stepsTotal = isValidRankIndex(cur) and math.abs(targetRank - cur) or 0,
        }
        targets[#targets + 1] = rec
        byName[rec.name] = rec
    end
    return {
        targetRank = targetRank,
        targets = targets,
        byName = byName,
    }
end

local function stopMassRankWithReason(reason)
    massRankState.phase = 'stopped'
    massRankState.stopReason = reason
    massRankState.wave = nil
    massRankState.armed = false
    massRankState.retryScheduled = false
    massRankState.waveToken = massRankState.waveToken + 1
    if massRankPanel and massRankPanel.executeButton then
        clearRankConfirmAttributes(massRankPanel.executeButton)
    end
    recomputeMassRankCounts()
end

local function validateSnapshotAgainstLiveRoster(live)
    local snapshot = massRankState.snapshot
    if not snapshot then return false end
    for _, rec in ipairs(snapshot.targets) do
        if rec.status == 'pending' then
            local liveMember = live.byName[rec.name]
            if not liveMember then
                rec.status = 'error'
                stopMassRankWithReason(string.format(T('Персонаж %s зник зі складу гільдії.'), rec.name))
                return false
            end
            if not isValidRankIndex(rec.currentExpectedRank) or liveMember.rankIndex ~= rec.currentExpectedRank then
                rec.status = 'error'
                stopMassRankWithReason(string.format(T('Неочікуваний ранг для %s.'), rec.name))
                return false
            end
            if not canMassModifyMember(liveMember, rec.targetRank, live.myRank) then
                rec.status = 'error'
                stopMassRankWithReason(T('Недостатньо прав для наступного кроку.'))
                return false
            end
            local dir = rec.targetRank < liveMember.rankIndex and -1 or 1
            local nextRank = liveMember.rankIndex + dir
            if not buildRankMacroText(liveMember.name, liveMember.rankIndex, nextRank) then
                rec.status = 'error'
                stopMassRankWithReason(string.format(T('Команда для %s перевищує ліміт 255 байтів.'), rec.name))
                return false
            end
        end
    end
    return true
end

local massRankDrawing = false

local function renderMassRankPanel(scrollOnly)
    if not massRankPanel or not massRankPanel:IsShown() or massRankDrawing then return end
    massRankDrawing = true
    local names = massRankPanel.cachedNames or getGuildRankNames()
    local myRank = getMyRankIndex()
    local snapshot = massRankState.snapshot
    local isLocked = snapshot ~= nil

    if not scrollOnly then
        names = getGuildRankNames()
        massRankPanel.cachedNames = names
        massRankPanel.altLookupCache = buildRosterLookup()
        if not isLocked then
            if not isValidRankIndex(massRankState.targetRank) or (isValidRankIndex(myRank) and massRankState.targetRank <= myRank) then
                massRankState.targetRank = nil
                for rankIndex = getMaxRankIndex(), 0, -1 do
                    if type(names[rankIndex]) == 'string' and names[rankIndex] ~= '' and (not isValidRankIndex(myRank) or rankIndex > myRank) then
                        massRankState.targetRank = rankIndex
                        break
                    end
                end
            end
        end

        if massRankPanel.targetDropdown then
            local activeTarget = snapshot and snapshot.targetRank or massRankState.targetRank
            local tLabel = isValidRankIndex(activeTarget)
                and formatRankName(names, activeTarget)
                or T('Оберіть ранг')
            UIDropDownMenu_SetText(massRankPanel.targetDropdown, T('В: ') .. tLabel)
        end
        if massRankPanel.fromDropdown then
            local fLabel = massRankState.fromRank == 'all' and T('Усі') or formatRankName(names, tonumber(massRankState.fromRank))
            UIDropDownMenu_SetText(massRankPanel.fromDropdown, T('З: ') .. fLabel)
        end
        if massRankPanel.roleDropdown then
            local roleLabels = { all = T('Усі'), alt = T('Лише Твінки'), main = T('Лише Мейни'), none = T('Без зв\'язку') }
            UIDropDownMenu_SetText(massRankPanel.roleDropdown, T('Тип: ') .. (roleLabels[massRankState.roleFilter] or T('Усі')))
        end
        if massRankPanel.waveDropdown then
            local wLabels = { [99] = T('Макс.'), [5] = T('5 осіб'), [3] = T('3 особи'), [1] = T('1 особа') }
            UIDropDownMenu_SetText(massRankPanel.waveDropdown, T('За клік: ') .. (wLabels[massRankState.waveCap] or T('Макс.')))
        end

        if massRankPanel.selectVisibleButton then
            if isLocked or massRankState.phase == 'waiting' then
                massRankPanel.selectVisibleButton:Disable()
            else
                massRankPanel.selectVisibleButton:Enable()
            end
        end
        if massRankPanel.clearSelectionButton then
            if isLocked or massRankState.phase == 'waiting' then
                massRankPanel.clearSelectionButton:Disable()
            else
                massRankPanel.clearSelectionButton:Enable()
            end
        end

        if massRankPanel.levelHeaderButton then
            local btn = massRankPanel.levelHeaderButton
            local active = massRankState.sortKey == 'level'
            local c = OldKraken.UIStyle and OldKraken.UIStyle.Colors or {}
            local mutedH = c.mutedText or {0.63, 0.67, 0.73}
            local goldH = c.brandGold or {0.88, 0.69, 0.32}
            if btn.label then
                local col = active and goldH or mutedH
                btn.label:SetTextColor(col[1], col[2], col[3])
            end
            if type(btn.sortArrow) == 'table' then
                btn.sortArrow:Show()
                local arrowCol = active and goldH or mutedH
                local widths = active and (massRankState.sortAscending and {1, 3, 5} or {5, 3, 1}) or {1, 3, 1}
                local offsets = {2, 0, -2}
                for idx = 1, 3 do
                    local bar = btn.sortArrow.bars[idx]
                    bar:SetColorTexture(arrowCol[1], arrowCol[2], arrowCol[3], active and 1 or 0.7)
                    bar:SetSize(widths[idx], 1)
                    bar:ClearAllPoints()
                    bar:SetPoint('CENTER', btn.sortArrow, 'CENTER', 0, offsets[idx])
                end
            end
        end

        massRankPanel.visibleCache = getMassRankVisibleMembers(massRankPanel.altLookupCache)
        local myRankArg = myRank ~= nil and myRank or false
        local selectedCount = 0
        if snapshot then
            selectedCount = #snapshot.targets
        else
            for _, member in ipairs(rosterData) do
                if massRankState.selected[member.name] and canMassModifyMember(member, massRankState.targetRank, myRankArg) then
                    selectedCount = selectedCount + 1
                end
            end
        end
        if massRankPanel.countLabel then
            massRankPanel.countLabel:SetText(string.format(T('Показано: %d · Обрано: %d'), #massRankPanel.visibleCache, selectedCount))
        end

        local wave, macroText, bytes = buildNextMassRankWave()
        local inWave = {}
        if wave then
            for _, w in ipairs(wave) do inWave[w.name] = true end
        end
        massRankPanel.inWaveCache = inWave
        massRankPanel.waveCache = wave or {}
        massRankPanel.macroTextCache = macroText or ''
        massRankPanel.bytesCache = bytes or 0
        massRankPanel.lastVisibleFirst = nil
        massRankPanel.lastVisibleCount = nil
        massRankPanel.lastVisibleTotal = nil
    end

    local visible = massRankPanel.visibleCache or {}
    local ROW_H = 30
    local scroll = massRankPanel.scroll
    local content = massRankPanel.content
    local viewport = tonumber(scroll:GetHeight()) or 330
    if viewport <= 0 then viewport = 330 end
    local fullHeight = math.max(1, #visible * ROW_H)
    if not scrollOnly then content:SetHeight(fullHeight) end
    local offset = math.max(0, math.min(tonumber(scroll:GetVerticalScroll()) or 0, math.max(0, #visible * ROW_H - viewport)))
    if offset ~= (tonumber(scroll:GetVerticalScroll()) or 0) then scroll:SetVerticalScroll(offset) end
    local first = math.floor(offset / ROW_H) + 1
    local rowPoolSize = #(massRankPanel.rows or {})
    local visibleCount = math.max(0, math.min(rowPoolSize, #visible - first + 1))
    if scrollOnly and first == massRankPanel.lastVisibleFirst and visibleCount == massRankPanel.lastVisibleCount and #visible == massRankPanel.lastVisibleTotal then
        massRankDrawing = false
        return
    end
    massRankPanel.lastVisibleFirst = first
    massRankPanel.lastVisibleCount = visibleCount
    massRankPanel.lastVisibleTotal = #visible

    local inWave = massRankPanel.inWaveCache or {}
    local wave = massRankPanel.waveCache or {}
    local macroText = massRankPanel.macroTextCache or ''
    local bytes = massRankPanel.bytesCache or 0
    local activeWave = nil
    if massRankState.wave then
        activeWave = {}
        for _, w in ipairs(massRankState.wave) do activeWave[w.name] = true end
    end
    local altLookup = massRankPanel.altLookupCache
    if not altLookup and not scrollOnly then
        altLookup = buildRosterLookup()
        massRankPanel.altLookupCache = altLookup
    end

    local colors = OldKraken.UIStyle and OldKraken.UIStyle.Colors or {}
    local muted = colors.mutedText or {0.63, 0.67, 0.73}
    local gold = colors.brandGold or {0.88, 0.69, 0.32}
    local success = colors.success or {0.41, 0.86, 0.55}
    local warning = colors.warning or {1, 0.76, 0.42}
    local danger = colors.danger or {1, 0.48, 0.43}
    local infoCol = colors.info or {0.40, 0.70, 1}
    local selEdge = colors.selEdge or {0.478, 0.541, 0.980}

    for i, row in ipairs(massRankPanel.rows or {}) do
        local idx = first + i - 1
        local entry = visible[idx]
        if not entry then
            row.entry = nil
            row:Hide()
        else
            local m = entry.member
            if not entry.altMetaResolved then
                if not altLookup then
                    altLookup = buildRosterLookup()
                    massRankPanel.altLookupCache = altLookup
                end
                entry.role, entry.mainName, entry.groupMembers = getMemberAltMeta(m, altLookup)
                entry.altMetaResolved = true
            end
            local snapRec = snapshot and snapshot.byName[m.name] or nil
            local activeTarget = snapRec and snapRec.targetRank or massRankState.targetRank
            local eligible = canMassModifyMember(m, activeTarget, myRank ~= nil and myRank or false)
            row.entry = entry
            row:SetPoint('TOPLEFT', content, 'TOPLEFT', 0, -((idx - 1) * ROW_H))
            row.stripe:SetShown(idx % 2 == 0)

            local checked = snapRec ~= nil or (massRankState.selected[m.name] == true and eligible)
            row.checkBtn:SetChecked(checked)
            if not isLocked and eligible and massRankState.phase ~= 'waiting' then
                row.checkBtn:Enable()
                row.checkBtn:SetAlpha(1)
            else
                row.checkBtn:Disable()
                row.checkBtn:SetAlpha(0.35)
            end

            if entry.role == 'main' then
                row.roleBadge:Show()
                row.roleBadge.text:SetText(T('М'))
                row.roleBadge.text:SetTextColor(gold[1], gold[2], gold[3])
                row.roleBadge.bg:SetColorTexture(gold[1], gold[2], gold[3], 0.18)
                row.roleBadge.tooltipTitle = T('Мейн групи')
                row.roleBadge.tooltipBody = entry.groupMembers and table.concat(entry.groupMembers, ', ') or ''
            elseif entry.role == 'alt' then
                row.roleBadge:Show()
                row.roleBadge.text:SetText(T('Т'))
                row.roleBadge.text:SetTextColor(selEdge[1], selEdge[2], selEdge[3])
                row.roleBadge.bg:SetColorTexture(selEdge[1], selEdge[2], selEdge[3], 0.20)
                row.roleBadge.tooltipTitle = T('Твінк')
                row.roleBadge.tooltipBody = T('Мейн: ') .. tostring(entry.mainName or '—')
            else
                row.roleBadge:Hide()
            end

            local cc = RAID_CLASS_COLORS and RAID_CLASS_COLORS[m.classFile]
            if cc then
                row.nameText:SetTextColor(cc.r, cc.g, cc.b)
            else
                row.nameText:SetTextColor(0.93, 0.94, 0.96)
            end
            row.nameText:SetText(m.name or '—')
            local memberLevel = parseMassRankLevel(m.level)
            row.levelText:SetText(memberLevel and tostring(memberLevel) or '—')
            row.curRankText:SetText(m.rank or (isValidRankIndex(m.rankIndex) and formatRankName(names, m.rankIndex) or '—'))

            if isValidRankIndex(myRank) and isValidRankIndex(m.rankIndex) and m.rankIndex <= myRank then
                row.previewText:SetText(T('— (ранг >= вашого)'))
                row.previewText:SetTextColor(muted[1], muted[2], muted[3])
                row.stepsText:SetText('—')
            elseif isValidRankIndex(m.rankIndex) and m.rankIndex == activeTarget then
                row.previewText:SetText(T('Вже цільовий ранг'))
                row.previewText:SetTextColor(muted[1], muted[2], muted[3])
                row.stepsText:SetText('0')
            elseif isValidRankIndex(activeTarget) and isValidRankIndex(m.rankIndex) then
                local arrow = activeTarget < m.rankIndex and '(+) ' or '(-) '
                row.previewText:SetText(arrow .. formatRankName(names, activeTarget))
                if activeTarget < m.rankIndex then
                    row.previewText:SetTextColor(success[1], success[2], success[3])
                else
                    row.previewText:SetTextColor(warning[1], warning[2], warning[3])
                end
                row.stepsText:SetText(tostring(math.abs(activeTarget - m.rankIndex)))
            else
                row.previewText:SetText('—')
                row.stepsText:SetText('—')
            end

            local st = snapRec and snapRec.status or nil
            if not snapRec and isValidRankIndex(myRank) and isValidRankIndex(m.rankIndex) and m.rankIndex <= myRank then
                row.statusText:SetText(T('Недостатньо прав'))
                row.statusText:SetTextColor(muted[1], muted[2], muted[3])
            elseif st == 'sending' or (massRankState.phase == 'waiting' and activeWave and activeWave[m.name]) then
                row.statusText:SetText(T('Команду відправлено…'))
                row.statusText:SetTextColor(infoCol[1], infoCol[2], infoCol[3])
            elseif st == 'confirmed' then
                row.statusText:SetText(T('[OK] Підтверджено ростером'))
                row.statusText:SetTextColor(success[1], success[2], success[3])
            elseif st == 'unknown' then
                row.statusText:SetText(T('[?] Результат невідомий'))
                row.statusText:SetTextColor(warning[1], warning[2], warning[3])
            elseif st == 'error' then
                row.statusText:SetText(T('[X] Зупинено'))
                row.statusText:SetTextColor(danger[1], danger[2], danger[3])
            elseif massRankState.phase ~= 'stopped' and inWave[m.name] then
                row.statusText:SetText(string.format(T('У хвилі #%d'), massRankState.waveNumber))
                row.statusText:SetTextColor(selEdge[1], selEdge[2], selEdge[3])
            elseif checked then
                if massRankState.phase == 'stopped' then
                    row.statusText:SetText(T('Зупинено'))
                    row.statusText:SetTextColor(muted[1], muted[2], muted[3])
                else
                    row.statusText:SetText(T('В черзі'))
                    row.statusText:SetTextColor(0.93, 0.94, 0.96)
                end
            else
                row.statusText:SetText('')
            end
            row:Show()
        end
    end

    local countersLine = ''
    if snapshot or massRankState.sentCommands > 0 or massRankState.confirmedSteps > 0 or massRankState.unknownCount > 0 then
        countersLine = string.format(
            T('Підтверджено: %d · Відправлено: %d · Невідомо: %d'),
            massRankState.confirmedSteps,
            massRankState.sentCommands,
            massRankState.unknownCount
        )
    end
    massRankPanel.macroText:SetText(countersLine)

    local function setExecButtonState(isDanger, enabled, alphaVal)
        local btn = massRankPanel.executeButton
        if not btn then return end
        if enabled then btn:Enable() else btn:Disable() end
        if type(btn.SetAlpha) == 'function' then
            btn:SetAlpha(alphaVal or (enabled and 1 or 0.45))
        end
        local fillCol = isDanger and (colors.dangerButton or {0.38, 0.12, 0.13, 1}) or (colors.primaryButton or {0.20, 0.31, 0.56, 1})
        local edgeCol = isDanger and (colors.dangerButtonEdge or {0.82, 0.32, 0.30, 1}) or (colors.primaryButtonEdge or {0.33, 0.47, 0.76, 1})
        for _, t in ipairs(btn.fillParts or {}) do
            t:SetVertexColor(fillCol[1], fillCol[2], fillCol[3], fillCol[4] or 1)
            t.color = fillCol
        end
        for _, t in ipairs(btn.ringParts or {}) do
            t:SetVertexColor(edgeCol[1], edgeCol[2], edgeCol[3], edgeCol[4] or 1)
            t.color = edgeCol
        end
    end

    if massRankState.phase == 'stopped' then
        massRankPanel.summaryText:SetText(T('Зупинено: ') .. tostring(massRankState.stopReason or ''))
        massRankPanel.summaryText:SetTextColor(danger[1], danger[2], danger[3])
        massRankPanel.bytesText:SetText(T('Макрос: 0 / 255 B'))
        setExecButtonState(true, false, 0.75)
        massRankPanel.executeButton:SetText(T('Зупинено'))
        massRankPanel.stopButton:Hide()
    elseif massRankState.phase == 'waiting' then
        massRankPanel.summaryText:SetText(string.format(T('Хвиля #%d: очікування GUILD_ROSTER_UPDATE...'), massRankState.waveNumber))
        massRankPanel.summaryText:SetTextColor(infoCol[1], infoCol[2], infoCol[3])
        setExecButtonState(false, false, 0.55)
        massRankPanel.executeButton:SetText(T('Очікування...'))
        massRankPanel.stopButton:Show()
    elseif massRankState.phase == 'completed' or (#wave == 0 and massRankState.completedWaves > 0) then
        massRankPanel.summaryText:SetText(string.format(T('Завершено за %d хвиль(і). Усі кроки підтверджено.'), massRankState.completedWaves))
        massRankPanel.summaryText:SetTextColor(success[1], success[2], success[3])
        massRankPanel.bytesText:SetText(T('Макрос: 0 / 255 B'))
        setExecButtonState(false, false, 0.45)
        massRankPanel.executeButton:SetText(T('Змінити ранги'))
        massRankPanel.stopButton:Hide()
    elseif #wave == 0 then
        massRankPanel.summaryText:SetText(T('Оберіть кандидатів (або відфільтруйте й натисніть «Обрати видимих»).'))
        massRankPanel.summaryText:SetTextColor(muted[1], muted[2], muted[3])
        massRankPanel.bytesText:SetText(T('Макрос: 0 / 255 B'))
        setExecButtonState(false, false, 0.45)
        massRankPanel.executeButton:SetText(T('Змінити ранги'))
        massRankPanel.stopButton:Hide()
    else
        local summaryLine = string.format(T('Хвиля #%d: %d ос. за 1 клік'), massRankState.waveNumber, #wave)
        if massRankState.lastNotice then
            summaryLine = massRankState.lastNotice .. ' | ' .. summaryLine
            massRankPanel.summaryText:SetTextColor(warning[1], warning[2], warning[3])
        else
            massRankPanel.summaryText:SetTextColor(0.93, 0.94, 0.96)
        end
        massRankPanel.summaryText:SetText(summaryLine)
        massRankPanel.bytesText:SetText(string.format(T('Макрос: %d / %d B'), bytes, MAX_SECURE_MACRO_BYTES))
        setExecButtonState(false, true, 1)
        massRankPanel.executeButton:SetText(string.format(T('Застосувати (%d ос.)'), #wave))
        massRankPanel.stopButton:SetShown(massRankState.completedWaves > 0 or snapshot ~= nil)
    end
    massRankDrawing = false
end

local function finalizeWaveTimeout()
    local pendingWave = massRankState.wave or {}
    local anyChanged = false
    for _, w in ipairs(pendingWave) do
        local rec = massRankState.snapshot and massRankState.snapshot.byName[w.name] or nil
        if rec then
            if rec.status == 'sending' then
                rec.status = 'unknown'
            elseif rec.status ~= 'unknown' and rec.status ~= 'error' then
                anyChanged = true
            end
        end
    end
    local reason = anyChanged
        and T('Частина хвилі не підтвердилася ростером. Натисніть «Скинути» перед продовженням.')
        or T('Сервер не підтвердив жодної зміни з хвилі.')
    stopMassRankWithReason(reason)
    renderMassRankPanel()
end

local function scheduleMassRankRetry(opToken, wToken)
    if massRankState.operationToken ~= opToken or massRankState.waveToken ~= wToken or massRankState.phase ~= 'waiting' then
        return
    end
    if massRankState.retryScheduled then return end
    if not C_Timer or type(C_Timer.After) ~= 'function' then
        if massRankState.confirmationRetries >= MAX_RANK_CONFIRMATION_RETRIES then
            finalizeWaveTimeout()
            return
        end
        massRankState.confirmationRetries = massRankState.confirmationRetries + 1
        Roster:RequestUpdate()
        return
    end
    massRankState.retryScheduled = true
    C_Timer.After(RANK_CONFIRMATION_RETRY_DELAY, function()
        if massRankState.operationToken ~= opToken or massRankState.waveToken ~= wToken or massRankState.phase ~= 'waiting' then
            return
        end
        massRankState.retryScheduled = false
        if massRankState.confirmationRetries >= MAX_RANK_CONFIRMATION_RETRIES then
            finalizeWaveTimeout()
            return
        end
        massRankState.confirmationRetries = massRankState.confirmationRetries + 1
        Roster:RequestUpdate()
        scheduleMassRankRetry(opToken, wToken)
    end)
end

local function handleMassRankRosterUpdate()
    if massRankState.phase ~= 'waiting' or not massRankState.wave or not massRankState.snapshot then return end
    local pending = 0
    local unexpected = false
    local stopReason = nil
    for _, w in ipairs(massRankState.wave) do
        local rec = massRankState.snapshot.byName[w.name]
        if rec and rec.status == 'sending' then
            local current = findRosterMemberByName(w.name)
            if not current then
                rec.status = 'error'
                if not stopReason then
                    stopReason = string.format(T('Персонаж %s зник зі складу гільдії.'), w.name)
                end
                unexpected = true
            elseif current.rankIndex == w.expectedNextRank then
                rec.currentExpectedRank = current.rankIndex
                rec.stepsDone = rec.stepsDone + 1
                massRankState.confirmedSteps = massRankState.confirmedSteps + 1
                if current.rankIndex == rec.targetRank then
                    rec.status = 'confirmed'
                else
                    rec.status = 'pending'
                end
            elseif current.rankIndex == w.sentFromRank then
                pending = pending + 1
            else
                rec.status = 'error'
                if not stopReason then
                    stopReason = string.format(T('Неочікуваний ранг для %s.'), w.name)
                end
                unexpected = true
            end
        end
    end
    if unexpected then
        for _, w in ipairs(massRankState.wave) do
            local rec = massRankState.snapshot.byName[w.name]
            if rec and rec.status == 'sending' then
                rec.status = 'unknown'
            end
        end
        stopMassRankWithReason(stopReason)
        renderMassRankPanel()
        return
    end
    if pending == 0 then
        massRankState.wave = nil
        massRankState.waveToken = massRankState.waveToken + 1
        massRankState.retryScheduled = false
        massRankState.confirmationRetries = 0
        massRankState.completedWaves = massRankState.completedWaves + 1
        massRankState.waveNumber = massRankState.waveNumber + 1
        local hasMorePending = false
        for _, rec in ipairs(massRankState.snapshot.targets) do
            if rec.status == 'pending' then
                hasMorePending = true
                break
            end
        end
        massRankState.phase = hasMorePending and 'idle' or 'completed'
    end
    renderMassRankPanel()
end

local function createMassRankPanel(hostFrame)
    if massRankPanel then return massRankPanel end
    local p = CreateFrame('Frame', 'OldKrakenRosterMassRankEmbedded', hostFrame)
    p:SetPoint('TOPLEFT', hostFrame, 'TOPLEFT', 0, -46)
    p:SetSize(900, 561)
    if p.SetFrameLevel and hostFrame.GetFrameLevel then
        p:SetFrameLevel((hostFrame:GetFrameLevel() or 1) + 10)
    end
    p:EnableMouse(true)
    if p.CreateTexture then
        local bg = p:CreateTexture(nil, 'BACKGROUND')
        bg:SetAllPoints(p)
        local c = OldKraken.UIStyle and OldKraken.UIStyle.Colors and OldKraken.UIStyle.Colors.window
        if bg.SetColorTexture then
            bg:SetColorTexture(c and c[1] or 0.025, c and c[2] or 0.035, c and c[3] or 0.055, 1)
        end
    end

    OldKraken.UIStyle.Panel(p, 0, 0, 900, 82)
    OldKraken.UIStyle.Panel(p, 0, -90, 900, 396)
    OldKraken.UIStyle.Panel(p, 0, -494, 900, 67)

    local fromDD = CreateFrame('Frame', 'OldKrakenMassRankFromDropdown', p, 'UIDropDownMenuTemplate')
    OldKraken.UIStyle.Dropdown(fromDD, {rounded = true})
    fromDD:SetPoint('TOPLEFT', p, 'TOPLEFT', -4, -6)
    UIDropDownMenu_SetWidth(fromDD, 144)
    UIDropDownMenu_JustifyText(fromDD, 'LEFT')
    UIDropDownMenu_Initialize(fromDD, function(_, level)
        if level ~= 1 then return end
        local allInfo = UIDropDownMenu_CreateInfo()
        allInfo.text = T('Усі ранги')
        allInfo.value = 'all'
        allInfo.checked = massRankState.fromRank == 'all'
        allInfo.func = function() massRankState.fromRank = 'all'; renderMassRankPanel() end
        UIDropDownMenu_AddButton(allInfo, level)
        local names = getGuildRankNames()
        for rankIndex = 0, getMaxRankIndex() do
            local rName = names[rankIndex]
            if type(rName) == 'string' and rName ~= '' then
                local idxStr = tostring(rankIndex)
                local info = UIDropDownMenu_CreateInfo()
                info.text = rName
                info.value = idxStr
                info.checked = massRankState.fromRank == idxStr
                info.func = function() massRankState.fromRank = idxStr; renderMassRankPanel() end
                UIDropDownMenu_AddButton(info, level)
            end
        end
    end)
    p.fromDropdown = fromDD

    local rankArrow = p:CreateFontString(nil, 'OVERLAY', 'GameFontHighlightSmall')
    rankArrow:SetPoint('TOPLEFT', p, 'TOPLEFT', 177, -15)
    if OldKraken.UIStyle.Font then OldKraken.UIStyle.Font(rankArrow, 12, true) end
    local arrowCol = OldKraken.UIStyle.Colors and OldKraken.UIStyle.Colors.brandGold or {0.88, 0.69, 0.32}
    rankArrow:SetTextColor(arrowCol[1], arrowCol[2], arrowCol[3])
    rankArrow:SetText('->')

    local targetDD = CreateFrame('Frame', 'OldKrakenMassRankTargetDropdown', p, 'UIDropDownMenuTemplate')
    OldKraken.UIStyle.Dropdown(targetDD, {rounded = true})
    targetDD:SetPoint('TOPLEFT', p, 'TOPLEFT', 180, -6)
    UIDropDownMenu_SetWidth(targetDD, 144)
    UIDropDownMenu_JustifyText(targetDD, 'LEFT')
    UIDropDownMenu_Initialize(targetDD, function(_, level)
        if level ~= 1 or massRankState.snapshot ~= nil then return end
        local names = getGuildRankNames()
        local myRank = getMyRankIndex()
        for rankIndex = 0, getMaxRankIndex() do
            local rName = names[rankIndex]
            if type(rName) == 'string' and rName ~= '' and (not isValidRankIndex(myRank) or rankIndex > myRank) then
                local idx = rankIndex
                local info = UIDropDownMenu_CreateInfo()
                info.text = rName
                info.value = idx
                info.checked = massRankState.targetRank == idx
                info.func = function()
                    if massRankState.snapshot ~= nil then return end
                    massRankState.targetRank = idx
                    resetMassRankOperation(false)
                    renderMassRankPanel()
                end
                UIDropDownMenu_AddButton(info, level)
            end
        end
    end)
    p.targetDropdown = targetDD

    local selectVisBtn = CreateFrame('Button', nil, p, 'UIPanelButtonTemplate')
    OldKraken.UIStyle.Button(selectVisBtn, nil, {rounded = true})
    selectVisBtn:SetSize(134, 28)
    selectVisBtn:SetPoint('TOPRIGHT', p, 'TOPRIGHT', -226, -9)
    selectVisBtn:SetText(T('Обрати видимих'))
    selectVisBtn:SetScript('OnClick', function()
        if massRankState.phase == 'waiting' or massRankState.snapshot ~= nil then return end
        local myRank = getMyRankIndex()
        local myRankArg = myRank ~= nil and myRank or false
        for _, entry in ipairs(p.visibleCache or {}) do
            if canMassModifyMember(entry.member, massRankState.targetRank, myRankArg) then
                massRankState.selected[entry.member.name] = true
            end
        end
        renderMassRankPanel()
    end)
    p.selectVisibleButton = selectVisBtn

    local clearBtn = CreateFrame('Button', nil, p, 'UIPanelButtonTemplate')
    OldKraken.UIStyle.Button(clearBtn, nil, {rounded = true})
    clearBtn:SetSize(118, 28)
    clearBtn:SetPoint('TOPRIGHT', p, 'TOPRIGHT', -100, -9)
    clearBtn:SetText(T('Зняти вибір'))
    clearBtn:SetScript('OnClick', function()
        if massRankState.phase == 'waiting' or massRankState.snapshot ~= nil then return end
        massRankState.selected = {}
        renderMassRankPanel()
    end)
    p.clearSelectionButton = clearBtn

    local resetBtn = CreateFrame('Button', nil, p, 'UIPanelButtonTemplate')
    OldKraken.UIStyle.Button(resetBtn, nil, {rounded = true})
    resetBtn:SetSize(82, 28)
    resetBtn:SetPoint('TOPRIGHT', p, 'TOPRIGHT', -12, -9)
    resetBtn:SetText(T('Скинути'))
    resetBtn:SetScript('OnClick', function()
        massRankState.fromRank = 'all'
        massRankState.roleFilter = 'all'
        massRankState.search = ''
        if p.searchBox and type(p.searchBox.SetText) == 'function' then
            p.searchBox:SetText('')
        end
        if p.searchHint then
            local focused = p.searchBox and type(p.searchBox.HasFocus) == 'function' and p.searchBox:HasFocus()
            p.searchHint:SetShown(not focused)
        end
        resetMassRankOperation(true)
        renderMassRankPanel()
    end)
    p.resetButton = resetBtn

    local searchBox = CreateFrame('EditBox', 'OldKrakenMassRankSearchBox', p, 'InputBoxTemplate')
    OldKraken.UIStyle.Input(searchBox, {rounded = true})
    searchBox:SetSize(204, 34)
    searchBox:SetPoint('TOPLEFT', p, 'TOPLEFT', 12, -43)
    searchBox:SetAutoFocus(false)
    searchBox:SetTextInsets(8, 8, 0, 0)
    local searchHint = searchBox:CreateFontString(nil, 'OVERLAY', 'GameFontHighlightSmall')
    searchHint:SetPoint('LEFT', searchBox, 'LEFT', 10, 0)
    searchHint:SetText(T("Ім'я або мейн..."))
    local hintMuted = OldKraken.UIStyle.Colors and OldKraken.UIStyle.Colors.mutedText or {0.63, 0.67, 0.73}
    searchHint:SetTextColor(hintMuted[1], hintMuted[2], hintMuted[3])
    searchHint:SetShown((massRankState.search or '') == '')
    searchBox:SetScript('OnEditFocusGained', function() searchHint:Hide() end)
    searchBox:SetScript('OnEditFocusLost', function(self) searchHint:SetShown((self:GetText() or '') == '') end)
    searchBox:SetScript('OnTextChanged', function(self)
        massRankState.search = self:GetText() or ''
        local focused = type(self.HasFocus) == 'function' and self:HasFocus()
        searchHint:SetShown(not focused and massRankState.search == '')
        renderMassRankPanel()
    end)
    searchBox:SetScript('OnEscapePressed', function(self) self:ClearFocus() end)
    p.searchBox = searchBox
    p.searchHint = searchHint

    local roleDD = CreateFrame('Frame', 'OldKrakenMassRankRoleDropdown', p, 'UIDropDownMenuTemplate')
    OldKraken.UIStyle.Dropdown(roleDD, {rounded = true})
    roleDD:SetPoint('TOPLEFT', p, 'TOPLEFT', 213, -42)
    UIDropDownMenu_SetWidth(roleDD, 135)
    UIDropDownMenu_JustifyText(roleDD, 'LEFT')
    UIDropDownMenu_Initialize(roleDD, function(_, level)
        if level ~= 1 then return end
        for _, opt in ipairs({{'all', T('Усі')}, {'alt', T('Лише Твінки')}, {'main', T('Лише Мейни')}, {'none', T('Без зв\'язку')}}) do
            local val, lbl = opt[1], opt[2]
            local info = UIDropDownMenu_CreateInfo()
            info.text = lbl
            info.value = val
            info.checked = massRankState.roleFilter == val
            info.func = function() massRankState.roleFilter = val; renderMassRankPanel() end
            UIDropDownMenu_AddButton(info, level)
        end
    end)
    p.roleDropdown = roleDD

    local waveDD = CreateFrame('Frame', 'OldKrakenMassRankWaveDropdown', p, 'UIDropDownMenuTemplate')
    OldKraken.UIStyle.Dropdown(waveDD, {rounded = true})
    waveDD:SetPoint('TOPLEFT', p, 'TOPLEFT', 373, -42)
    UIDropDownMenu_SetWidth(waveDD, 115)
    UIDropDownMenu_JustifyText(waveDD, 'LEFT')
    UIDropDownMenu_Initialize(waveDD, function(_, level)
        if level ~= 1 then return end
        for _, opt in ipairs({{99, T('Макс.')}, {5, T('5 осіб')}, {3, T('3 особи')}, {1, T('1 особа')}}) do
            local val, lbl = opt[1], opt[2]
            local info = UIDropDownMenu_CreateInfo()
            info.text = lbl
            info.value = val
            info.checked = massRankState.waveCap == val
            info.func = function()
                massRankState.waveCap = val
                renderMassRankPanel()
            end
            UIDropDownMenu_AddButton(info, level)
        end
    end)
    p.waveDropdown = waveDD

    local countLabel = p:CreateFontString(nil, 'OVERLAY', 'GameFontHighlightSmall')
    countLabel:SetPoint('RIGHT', p, 'TOPRIGHT', -14, -59)
    if OldKraken.UIStyle.Font then OldKraken.UIStyle.Font(countLabel, 12) end
    local mutedCol = OldKraken.UIStyle.Colors and OldKraken.UIStyle.Colors.mutedText or {0.63, 0.67, 0.73}
    countLabel:SetTextColor(mutedCol[1], mutedCol[2], mutedCol[3])
    p.countLabel = countLabel

    local function hdr(txt, x, w)
        local fs = p:CreateFontString(nil, 'OVERLAY', 'GameFontHighlightSmall')
        fs:SetPoint('TOPLEFT', p, 'TOPLEFT', x, -99)
        fs:SetWidth(w)
        fs:SetJustifyH('LEFT')
        if OldKraken.UIStyle.Font then OldKraken.UIStyle.Font(fs, 11, true) end
        fs:SetTextColor(mutedCol[1], mutedCol[2], mutedCol[3])
        fs:SetText(txt)
    end
    hdr(T("ІМ'Я · М/Т"), 42, 200)
    local levelHeaderBtn = CreateFrame('Button', nil, p)
    levelHeaderBtn:SetSize(45, 18)
    levelHeaderBtn:SetPoint('TOPLEFT', p, 'TOPLEFT', 241, -96)
    local goldCol = OldKraken.UIStyle.Colors and OldKraken.UIStyle.Colors.brandGold or {0.88, 0.69, 0.32}
    local levelArrow = CreateFrame('Frame', nil, levelHeaderBtn)
    levelArrow:SetSize(6, 6)
    levelArrow:SetPoint('LEFT', levelHeaderBtn, 'LEFT', 0, 0)
    levelArrow.bars = {}
    for idx = 1, 3 do
        local bar = levelArrow:CreateTexture(nil, 'OVERLAY')
        bar:SetColorTexture(mutedCol[1], mutedCol[2], mutedCol[3], 0.7)
        levelArrow.bars[idx] = bar
    end
    local levelHeaderText = levelHeaderBtn:CreateFontString(nil, 'OVERLAY', 'GameFontHighlightSmall')
    levelHeaderText:SetPoint('LEFT', levelArrow, 'RIGHT', 3, 0)
    levelHeaderText:SetJustifyH('LEFT')
    if OldKraken.UIStyle.Font then OldKraken.UIStyle.Font(levelHeaderText, 11, true) end
    levelHeaderText:SetTextColor(mutedCol[1], mutedCol[2], mutedCol[3])
    levelHeaderText:SetText(T('РІВ.'))
    levelHeaderBtn.label = levelHeaderText
    levelHeaderBtn.sortKey = 'level'
    levelHeaderBtn.sortArrow = levelArrow
    levelHeaderBtn:SetScript('OnClick', function()
        if massRankState.sortKey == 'level' then
            massRankState.sortAscending = not massRankState.sortAscending
        else
            massRankState.sortKey = 'level'
            massRankState.sortAscending = true
        end
        renderMassRankPanel()
    end)
    p.levelHeaderButton = levelHeaderBtn
    hdr(T('ПОТОЧНИЙ'), 294, 106)
    hdr(T("ПРЕВ'Ю"), 408, 166)
    hdr(T('КРОКИ'), 582, 52)
    hdr(T('СТАТУС'), 636, 233)

    local div = p:CreateTexture(nil, 'ARTWORK')
    div:SetPoint('TOPLEFT', p, 'TOPLEFT', 1, -118)
    div:SetSize(898, 1)
    div:SetColorTexture(unpack(OldKraken.UIStyle.Colors.divider))

    local scroll = CreateFrame('ScrollFrame', 'OldKrakenMassRankScrollFrame', p, 'UIPanelScrollFrameTemplate')
    scroll:SetPoint('TOPLEFT', p, 'TOPLEFT', 1, -120)
    scroll:SetPoint('BOTTOMRIGHT', p, 'BOTTOMRIGHT', -6, 74)
    scroll:EnableMouseWheel(true)
    if scroll.SetClipsChildren then pcall(scroll.SetClipsChildren, scroll, true) end
    if OldKraken.UIStyle.ScrollBar then OldKraken.UIStyle.ScrollBar(scroll, {inside = true, autoHide = false}) end
    local content = CreateFrame('Frame', nil, scroll)
    content:SetSize(876, 1)
    scroll:SetScrollChild(content)
    p.scroll = scroll
    p.content = content

    scroll:SetScript('OnMouseWheel', function(self, delta)
        local cur = self:GetVerticalScroll()
        local maxV = math.max(0, content:GetHeight() - self:GetHeight())
        self:SetVerticalScroll(math.max(0, math.min(maxV, cur - delta * 90)))
    end)
    scroll:SetScript('OnVerticalScroll', function() renderMassRankPanel(true) end)

    p.rows = {}
    local zebra = OldKraken.UIStyle.Colors.zebra or {1, 1, 1, 0.035}
    for i = 1, 12 do
        local row = CreateFrame('Frame', nil, content)
        row:SetSize(876, 30)
        local stripe = row:CreateTexture(nil, 'BACKGROUND')
        stripe:SetAllPoints(row)
        stripe:SetColorTexture(unpack(zebra))
        row.stripe = stripe

        local cb = CreateFrame('CheckButton', nil, row, 'UICheckButtonTemplate')
        cb:SetSize(22, 22)
        cb:SetPoint('LEFT', row, 'LEFT', 10, 0)
        cb:SetScript('OnClick', function(self)
            if not row.entry or massRankState.snapshot ~= nil or massRankState.phase == 'waiting' then return end
            local name = row.entry.member.name
            massRankState.selected[name] = self:GetChecked() == true
            renderMassRankPanel()
        end)
        row.checkBtn = cb

        local badge = CreateFrame('Frame', nil, row)
        badge:SetSize(16, 16)
        badge:SetPoint('LEFT', row, 'LEFT', 40, 0)
        badge:EnableMouse(true)
        local bBg = badge:CreateTexture(nil, 'BACKGROUND')
        bBg:SetAllPoints(badge)
        badge.bg = bBg
        local bTxt = badge:CreateFontString(nil, 'OVERLAY', 'GameFontHighlightSmall')
        bTxt:SetPoint('CENTER', badge, 'CENTER', 0, 0)
        if OldKraken.UIStyle.Font then OldKraken.UIStyle.Font(bTxt, 10, true) end
        badge.text = bTxt
        badge:SetScript('OnEnter', function(self)
            if not self.tooltipTitle or not GameTooltip then return end
            GameTooltip:SetOwner(self, 'ANCHOR_RIGHT')
            GameTooltip:SetText(self.tooltipTitle)
            if self.tooltipBody and self.tooltipBody ~= '' then
                GameTooltip:AddLine(self.tooltipBody, 0.9, 0.9, 0.9, true)
            end
            GameTooltip:Show()
        end)
        badge:SetScript('OnLeave', function() if GameTooltip then GameTooltip:Hide() end end)
        row.roleBadge = badge

        local function colFS(x, w, just)
            local fs = row:CreateFontString(nil, 'OVERLAY', 'GameFontHighlightSmall')
            fs:SetPoint('LEFT', row, 'LEFT', x, 0)
            fs:SetWidth(w)
            fs:SetJustifyH(just or 'LEFT')
            if fs.SetWordWrap then fs:SetWordWrap(false) end
            if OldKraken.UIStyle.Font then OldKraken.UIStyle.Font(fs, 12) end
            return fs
        end
        row.nameText = colFS(60, 182)
        row.levelText = colFS(250, 36)
        row.levelText:SetTextColor(mutedCol[1], mutedCol[2], mutedCol[3])
        row.curRankText = colFS(294, 106)
        row.previewText = colFS(408, 166)
        row.stepsText = colFS(582, 42, 'CENTER')
        row.statusText = colFS(636, 233)
        row:Hide()
        p.rows[i] = row
    end

    local summaryText = p:CreateFontString(nil, 'OVERLAY', 'GameFontHighlightSmall')
    summaryText:SetPoint('TOPLEFT', p, 'TOPLEFT', 14, -504)
    summaryText:SetWidth(710)
    summaryText:SetJustifyH('LEFT')
    if summaryText.SetWordWrap then summaryText:SetWordWrap(false) end
    if OldKraken.UIStyle.Font then OldKraken.UIStyle.Font(summaryText, 12, true) end
    p.summaryText = summaryText

    local bytesText = p:CreateFontString(nil, 'OVERLAY', 'GameFontHighlightSmall')
    bytesText:SetPoint('TOPRIGHT', p, 'TOPRIGHT', -14, -504)
    if OldKraken.UIStyle.Font then OldKraken.UIStyle.Font(bytesText, 11) end
    bytesText:SetTextColor(mutedCol[1], mutedCol[2], mutedCol[3])
    p.bytesText = bytesText

    local macroText = p:CreateFontString(nil, 'OVERLAY', 'GameFontHighlightSmall')
    macroText:SetPoint('TOPLEFT', p, 'TOPLEFT', 14, -528)
    macroText:SetWidth(580)
    macroText:SetJustifyH('LEFT')
    if macroText.SetWordWrap then macroText:SetWordWrap(false) end
    if OldKraken.UIStyle.Font then OldKraken.UIStyle.Font(macroText, 11) end
    macroText:SetTextColor(mutedCol[1], mutedCol[2], mutedCol[3])
    p.macroText = macroText

    local stopBtn = CreateFrame('Button', nil, p, 'UIPanelButtonTemplate')
    OldKraken.UIStyle.Button(stopBtn, 'danger', {rounded = true})
    stopBtn:SetSize(96, 28)
    stopBtn:SetPoint('BOTTOMRIGHT', p, 'BOTTOMRIGHT', -176, 10)
    stopBtn:SetText(T('Зупинити'))
    stopBtn:SetScript('OnClick', function()
        if massRankState.snapshot and massRankState.wave then
            for _, w in ipairs(massRankState.wave) do
                local rec = massRankState.snapshot.byName[w.name]
                if rec and rec.status == 'sending' then
                    rec.status = 'unknown'
                end
            end
        end
        stopMassRankWithReason(T('користувачем. Натисніть «Скинути».'))
        renderMassRankPanel()
    end)
    stopBtn:Hide()
    p.stopButton = stopBtn

    local execBtn = CreateFrame('Button', nil, p, 'UIPanelButtonTemplate, SecureActionButtonTemplate')
    OldKraken.UIStyle.Button(execBtn, 'primary', {rounded = true})
    execBtn:SetSize(156, 28)
    execBtn:SetPoint('BOTTOMRIGHT', p, 'BOTTOMRIGHT', -12, 10)
    execBtn:SetText(T('Змінити ранги'))
    if type(execBtn.RegisterForClicks) == 'function' then execBtn:RegisterForClicks('LeftButtonUp') end
    execBtn:SetAttribute('useOnKeyDown', false)
    clearRankConfirmAttributes(execBtn)
    execBtn:Disable()
    p.executeButton = execBtn

    execBtn:SetScript('PreClick', function(self)
        massRankState.armed = false
        if isInCombatLockdown() then
            massRankState.lastNotice = T('Неможливо змінювати ранги під час бою.')
            chatError(massRankState.lastNotice)
            renderMassRankPanel()
            return
        end
        if massRankState.phase ~= 'idle' then
            clearRankConfirmAttributes(self)
            return
        end
        local live, liveErr = readLiveRosterSnapshot()
        if not live then
            stopMassRankWithReason(liveErr)
            renderMassRankPanel()
            return
        end
        if not massRankState.snapshot then
            massRankState.snapshot = createMassRankSnapshotFromLive(live)
        end
        if not massRankState.snapshot then
            clearRankConfirmAttributes(self)
            return
        end
        if not validateSnapshotAgainstLiveRoster(live) then
            renderMassRankPanel()
            return
        end
        local wave, macro, _, waveErr = buildNextMassRankWave(live)
        if waveErr then
            stopMassRankWithReason(waveErr)
            renderMassRankPanel()
            return
        end
        if not wave or #wave == 0 or not macro or macro == '' then
            clearRankConfirmAttributes(self)
            return
        end
        self:SetAttribute('type', 'macro')
        self:SetAttribute('macrotext', macro)
        massRankState.wave = wave
        massRankState.armed = true
        massRankState.lastNotice = nil
        massRankState.confirmationRetries = 0
        massRankState.retryScheduled = false
    end)

    execBtn:SetScript('PostClick', function(self)
        clearRankConfirmAttributes(self)
        if not massRankState.armed or not massRankState.wave or not massRankState.snapshot then return end
        massRankState.armed = false
        massRankState.phase = 'waiting'
        massRankState.waveToken = massRankState.waveToken + 1
        massRankState.sentCommands = massRankState.sentCommands + #massRankState.wave
        for _, w in ipairs(massRankState.wave) do
            local rec = massRankState.snapshot.byName[w.name]
            if rec then
                rec.status = 'sending'
            end
        end
        renderMassRankPanel()
        local opToken = massRankState.operationToken
        local wToken = massRankState.waveToken
        if C_Timer and type(C_Timer.After) == 'function' then
            C_Timer.After(0.5, function()
                if massRankState.operationToken ~= opToken or massRankState.waveToken ~= wToken or massRankState.phase ~= 'waiting' then
                    return
                end
                Roster:RequestUpdate()
                scheduleMassRankRetry(opToken, wToken)
            end)
        else
            Roster:RequestUpdate()
            scheduleMassRankRetry(opToken, wToken)
        end
    end)

    p:SetScript('OnHide', function()
        if massRankPanel and massRankPanel.executeButton then
            clearRankConfirmAttributes(massRankPanel.executeButton)
        end
        massRankState.armed = false
        massRankState.retryScheduled = false
        massRankState.waveToken = massRankState.waveToken + 1
        if massRankState.phase == 'waiting' then
            if massRankState.snapshot and massRankState.wave then
                for _, w in ipairs(massRankState.wave) do
                    local rec = massRankState.snapshot.byName[w.name]
                    if rec and rec.status == 'sending' then
                        rec.status = 'unknown'
                    end
                end
            end
            stopMassRankWithReason(T('операцію зупинено через закриття вкладки.'))
        end
    end)

    p:Hide()
    massRankPanel = p
    return p
end

local function ensureMemberMenu()
    if memberMenu then return memberMenu end
    local colors = OldKraken.UIStyle and OldKraken.UIStyle.Colors or {}
    local catcher = CreateFrame('Button', nil, UIParent)
    catcher:SetFrameStrata('FULLSCREEN')
    catcher:SetAllPoints(UIParent)
    catcher:EnableMouse(true)
    if type(catcher.RegisterForClicks) == 'function' then
        catcher:RegisterForClicks('LeftButtonUp', 'RightButtonUp')
    end
    catcher:Hide()

    local menu = CreateFrame('Frame', 'OldKrakenRosterMemberMenu', UIParent)
    menu:SetFrameStrata('FULLSCREEN_DIALOG')
    menu:SetClampedToScreen(true)
    menu:EnableMouse(true)
    menu:Hide()
    if type(UISpecialFrames) == 'table' then
        table.insert(UISpecialFrames, 'OldKrakenRosterMemberMenu')
    end

    local bg = menu:CreateTexture(nil, 'BACKGROUND', nil, -7)
    bg:SetAllPoints(menu)
    local panelColor = colors.panel or {0.055, 0.07, 0.095, 0.96}
    bg:SetColorTexture(panelColor[1], panelColor[2], panelColor[3], 0.98)

    local edgeColor = colors.buttonEdge or {0.20, 0.23, 0.29, 0.85}
    for _, side in ipairs({'TOP', 'BOTTOM', 'LEFT', 'RIGHT'}) do
        local edge = menu:CreateTexture(nil, 'BORDER', nil, -6)
        if type(edge.SetSnapToPixelGrid) == 'function' then edge:SetSnapToPixelGrid(false) end
        if type(edge.SetTexelSnappingBias) == 'function' then edge:SetTexelSnappingBias(0) end
        if side == 'TOP' or side == 'BOTTOM' then
            edge:SetPoint(side .. 'LEFT', menu, side .. 'LEFT', 0, 0)
            edge:SetPoint(side .. 'RIGHT', menu, side .. 'RIGHT', 0, 0)
            edge:SetHeight(1.5)
        else
            edge:SetPoint('TOP' .. side, menu, 'TOP' .. side, 0, 0)
            edge:SetPoint('BOTTOM' .. side, menu, 'BOTTOM' .. side, 0, 0)
            edge:SetWidth(1.5)
        end
        edge:SetColorTexture(edgeColor[1], edgeColor[2], edgeColor[3], edgeColor[4] or 1)
    end

    local title = menu:CreateFontString(nil, 'OVERLAY', 'GameFontNormal')
    title:SetPoint('TOPLEFT', menu, 'TOPLEFT', 14, -12)
    title:SetPoint('TOPRIGHT', menu, 'TOPRIGHT', -14, -12)
    if type(title.SetJustifyH) == 'function' then title:SetJustifyH('LEFT') end
    if OldKraken.UIStyle and OldKraken.UIStyle.Font then
        OldKraken.UIStyle.Font(title, 13, true)
    end
    local gold = colors.brandGold or {0.88, 0.69, 0.32}
    title:SetTextColor(gold[1], gold[2], gold[3])
    menu.title = title

    local divider = menu:CreateTexture(nil, 'ARTWORK')
    if type(divider.SetSnapToPixelGrid) == 'function' then divider:SetSnapToPixelGrid(false) end
    if type(divider.SetTexelSnappingBias) == 'function' then divider:SetTexelSnappingBias(0) end
    divider:SetHeight(2)
    local divColor = colors.divider or {0.20, 0.23, 0.29, 0.85}
    divider:SetColorTexture(divColor[1], divColor[2], divColor[3], divColor[4] or 0.9)
    divider:Hide()
    menu.divider = divider

    menu.buttons = {}
    menu.items = {}
    menu.catcher = catcher
    catcher:SetScript('OnClick', function(_, mouseButton)
        menu:Hide()
        if mouseButton == 'RightButton' and rosterFrame and rosterFrame.IsVisible and rosterFrame:IsVisible()
            and type(GetCursorPosition) == 'function' then
            local cx, cy = GetCursorPosition()
            if not cx or not cy then return end
            local scroll = rosterFrame.scrollFrame
            if scroll and type(scroll.GetLeft) == 'function' and type(scroll.GetEffectiveScale) == 'function' then
                local seff = tonumber((scroll:GetEffectiveScale())) or 1
                local sl, sr, sb, st = scroll:GetLeft(), scroll:GetRight(), scroll:GetBottom(), scroll:GetTop()
                if sl and sr and sb and st and seff > 0 then
                    local sx, sy = cx / seff, cy / seff
                    if sx < sl or sx > sr or sy < sb or sy > st then return end
                end
            end
            for _, row in ipairs(rowFrames) do
                if row and row.member and row.IsVisible and row:IsVisible() and type(row.GetLeft) == 'function' then
                    local eff = (type(row.GetEffectiveScale) == 'function' and tonumber((row:GetEffectiveScale()))) or 1
                    local l, r, b, t = row:GetLeft(), row:GetRight(), row:GetBottom(), row:GetTop()
                    if l and r and b and t and eff > 0 then
                        local x, y = cx / eff, cy / eff
                        if x >= l and x <= r and y >= b and y <= t then
                            ShowMemberMenu(row)
                            return
                        end
                    end
                end
            end
        end
    end)
    menu:SetScript('OnShow', function() catcher:Show() end)
    menu:SetScript('OnHide', function() catcher:Hide() end)
    if rosterFrame and type(rosterFrame.HookScript) == 'function' then
        rosterFrame:HookScript('OnHide', function() menu:Hide() end)
    end
    memberMenu = menu
    return menu
end

local function ensureMenuButton(menu, index)
    if menu.buttons[index] then return menu.buttons[index] end
    local btn = CreateFrame('Button', nil, menu)
    btn:SetHeight(24)
    local label = btn:CreateFontString(nil, 'OVERLAY', 'GameFontNormal')
    label:SetPoint('LEFT', btn, 'LEFT', 8, 0)
    label:SetPoint('RIGHT', btn, 'RIGHT', -8, 0)
    if type(label.SetJustifyH) == 'function' then label:SetJustifyH('LEFT') end
    if OldKraken.UIStyle and OldKraken.UIStyle.Font then
        OldKraken.UIStyle.Font(label, 13)
    end
    local hover = btn:CreateTexture(nil, 'HIGHLIGHT')
    hover:SetAllPoints(btn)
    btn:SetHighlightTexture(hover)
    btn.label = label
    btn.hover = hover
    menu.buttons[index] = btn
    return btn
end

local function ShowMemberMenu(row)
    local member = row.member
    if not member then return end
    if GameTooltip then GameTooltip:Hide() end
    local menu = ensureMemberMenu()
    local colors = OldKraken.UIStyle and OldKraken.UIStyle.Colors or {}
    local textColor = colors.text or {0.93, 0.94, 0.96}
    local mutedColor = colors.mutedText or {0.63, 0.67, 0.73}
    local dangerColor = colors.danger or {1, 0.48, 0.43}
    local actionBlue = colors.actionBlue or {0.24, 0.38, 0.75, 0.24}

    local items = {
        { text = T('Відкрити профіль'), func = function() if OpenMemberProfile then OpenMemberProfile(member) end end },
        { text = T('Запросити в групу'), disabled = not member.isOnline, func = function() OldKraken:InvitePlayer(member.name) end },
        { text = T('Шепнути'), disabled = not member.isOnline, func = function() ChatFrame_SendTell(member.name) end },
        { text = T("Скопіювати ім'я"), func = function() CopyName(member.name) end },
    }
    if CanKickMember(member) then
        items[#items + 1] = {
            text = T('Вигнати з гільдії'),
            danger = true,
            dividerBefore = true,
            func = function() OpenKickDialog(member) end,
        }
    end
    menu.items = items
    menu.memberName = member.name
    menu.title:SetText(member.name)

    local maxW = (type(menu.title.GetStringWidth) == 'function' and menu.title:GetStringWidth()) or 0
    for i = 1, #items do
        local item = items[i]
        local btn = ensureMenuButton(menu, i)
        btn.label:SetText(item.text)
        local w = (type(btn.label.GetStringWidth) == 'function' and btn.label:GetStringWidth()) or 0
        if w > maxW then maxW = w end
    end
    local menuWidth = math.max(195, math.ceil(maxW) + 32)

    local y = -38
    local hasDivider = false
    for i = 1, #items do
        local item = items[i]
        local btn = menu.buttons[i]
        if item.dividerBefore then
            hasDivider = true
            y = y - 4
            menu.divider:ClearAllPoints()
            menu.divider:SetPoint('TOPLEFT', menu, 'TOPLEFT', 10, y)
            menu.divider:SetPoint('TOPRIGHT', menu, 'TOPRIGHT', -10, y)
            menu.divider:Show()
            y = y - 6
        end
        btn:ClearAllPoints()
        btn:SetPoint('TOPLEFT', menu, 'TOPLEFT', 6, y)
        btn:SetPoint('TOPRIGHT', menu, 'TOPRIGHT', -6, y)
        if item.disabled then
            btn.label:SetTextColor(mutedColor[1], mutedColor[2], mutedColor[3])
            btn.hover:SetColorTexture(0, 0, 0, 0)
            if type(btn.Disable) == 'function' then btn:Disable() end
        elseif item.danger then
            btn.label:SetTextColor(dangerColor[1], dangerColor[2], dangerColor[3])
            btn.hover:SetColorTexture(0.82, 0.24, 0.22, 0.28)
            if type(btn.Enable) == 'function' then btn:Enable() end
        else
            btn.label:SetTextColor(textColor[1], textColor[2], textColor[3])
            btn.hover:SetColorTexture(actionBlue[1], actionBlue[2], actionBlue[3], actionBlue[4] or 0.24)
            if type(btn.Enable) == 'function' then btn:Enable() end
        end
        btn:SetScript('OnClick', function()
            if item.disabled then return end
            menu:Hide()
            item.func()
        end)
        btn:Show()
        y = y - 24
    end
    for i = #items + 1, #menu.buttons do
        menu.buttons[i]:Hide()
    end
    if not hasDivider then menu.divider:Hide() end

    menu:SetSize(menuWidth, math.abs(y) + 10)
    local scale = (UIParent and type(UIParent.GetEffectiveScale) == 'function' and UIParent:GetEffectiveScale()) or 1
    if scale <= 0 then scale = 1 end
    local cx, cy = 0, 0
    if type(GetCursorPosition) == 'function' then
        cx, cy = GetCursorPosition()
    end
    menu:ClearAllPoints()
    menu:SetPoint('TOPLEFT', UIParent, 'BOTTOMLEFT', (cx or 0) / scale, (cy or 0) / scale)
    menu:Show()
end

local ROSTER_DEFAULTS = { status = "all", sort = "level", ascending = true, class = "ALL", search = "" }

local function GetSettings()
    if not OldKraken.DB then
        return nil
    end

    if type(OldKraken.DB.settings) ~= "table" then
        OldKraken.DB.settings = {}
    end
    if type(OldKraken.DB.settings.roster) ~= "table" then
        OldKraken.DB.settings.roster = {}
    end
    local target = OldKraken.DB.settings.roster
    for key, value in pairs(ROSTER_DEFAULTS) do
        if target[key] == nil then
            target[key] = value
        end
    end
    if target.class == "" then
        target.class = "ALL"
    end
    if target.sort == "" then
        target.sort = "level"
    end
    settings = target
    return settings
end

local function SafeText(value, fallback)
    if value == nil or value == "" then
        return fallback or "-"
    end
    return tostring(value)
end

local function ClassLabel(classToken, fallbackName)
    if classToken == "ALL" then
        return T("Усі класи")
    end

    if type(classToken) == "string" and CLASS_NAMES[classToken] then
        return CLASS_NAMES[classToken]
    end

    if fallbackName ~= nil and fallbackName ~= "" then
        return tostring(fallbackName)
    end

    if classToken ~= nil and classToken ~= "" then
        return tostring(classToken)
    end

    return T("Усі класи")
end

local cachedGuildRanks = nil

local function CollectGuildRanks()
    if cachedGuildRanks then return cachedGuildRanks end
    local byKey = {}
    local list = {}
    for _, member in ipairs(rosterData) do
        local key = member.rankIndex ~= nil and ('i:' .. tostring(member.rankIndex)) or (member.rank and ('n:' .. member.rank) or nil)
        if key and not byKey[key] then
            byKey[key] = true
            list[#list + 1] = {
                key = key,
                index = member.rankIndex,
                name = member.rank or tostring(member.rankIndex or ''),
            }
        end
    end
    table.sort(list, function(a, b)
        if a.index ~= b.index then
            return (a.index or 99) < (b.index or 99)
        end
        return (a.name or '') < (b.name or '')
    end)
    cachedGuildRanks = list
    return list
end

local function RankFilterLabel(value)
    if value == 'all' then return T("Ранг: усі") end
    for _, r in ipairs(CollectGuildRanks()) do
        if r.key == value then return T("Ранг: ") .. r.name end
    end
    return T("Ранг: усі")
end

local function calcStatsPercent(count, total)
    if not total or total <= 0 or not count or count <= 0 then return 0 end
    return math.floor((count * 100) / total + 0.5)
end

local function createStatsPanelFrame(parent, edgeKey)
    if OldKraken.UIStyle and type(OldKraken.UIStyle.PanelFrame) == 'function' then
        return OldKraken.UIStyle.PanelFrame(parent, edgeKey)
    end
    local f = CreateFrame('Frame', nil, parent)
    return f
end

local function getReadOnlyRosterSource()
    if #rosterData > 0 then return rosterData end
    if IsInGuild and IsInGuild() and type(GetNumGuildMembers) == 'function' and type(GetGuildRosterInfo) == 'function' then
        local numTotal = GetNumGuildMembers()
        local totalNum = tonumber(numTotal) or 0
        if totalNum > 0 then
            local temp = {}
            for index = 1, totalNum do
                local name, rankName, rankIndex, level, _, zone, _, _, isOnline, _, classFileName = GetGuildRosterInfo(index)
                if name then
                    local parsedRank = tonumber(rankIndex)
                    if parsedRank ~= nil and not isValidRankIndex(parsedRank) then
                        parsedRank = nil
                    end
                    temp[#temp + 1] = {
                        name = name,
                        rank = rankName or '',
                        rankIndex = parsedRank,
                        level = tonumber(level) or 0,
                        classFile = classFileName,
                        zone = zone or '',
                        isOnline = isOnline == true,
                    }
                end
            end
            return temp
        end
    end
    return rosterData
end

local function ComputeRosterStats(scope)
    local activeScope = (scope == 'online') and 'online' or 'all'
    local classCounts = {}
    for _, token in ipairs(CLASS_ORDER) do
        classCounts[token] = 0
    end
    local levelCounts = {}
    for _, bucket in ipairs(LEVEL_BUCKETS) do
        levelCounts[bucket.key] = 0
    end
    local knownRanks = CollectGuildRanks()
    local rankCounts = {}
    for _, r in ipairs(knownRanks) do
        rankCounts[r.key] = 0
    end

    local totalInScope = 0
    local source = getReadOnlyRosterSource()
    for _, member in ipairs(source) do
        if activeScope == 'all' or member.isOnline then
            totalInScope = totalInScope + 1
            local cf = member.classFile
            if cf and classCounts[cf] ~= nil then
                classCounts[cf] = classCounts[cf] + 1
            end
            local lvl = tonumber(member.level) or 0
            for _, bucket in ipairs(LEVEL_BUCKETS) do
                if lvl >= bucket.min and (bucket.key == '60' or lvl <= bucket.max) then
                    levelCounts[bucket.key] = levelCounts[bucket.key] + 1
                    break
                end
            end
            local rk = member.rankIndex ~= nil and ('i:' .. tostring(member.rankIndex)) or (member.rank and ('n:' .. member.rank) or nil)
            if rk and rankCounts[rk] ~= nil then
                rankCounts[rk] = rankCounts[rk] + 1
            end
        end
    end

    local maxClass = 0
    for _, token in ipairs(CLASS_ORDER) do
        if classCounts[token] > maxClass then maxClass = classCounts[token] end
    end
    local classes = {}
    for _, token in ipairs(CLASS_ORDER) do
        local c = classCounts[token]
        classes[#classes + 1] = {
            token = token,
            name = ClassLabel(token),
            count = c,
            percent = calcStatsPercent(c, totalInScope),
            ratio = maxClass > 0 and (c / maxClass) or 0,
        }
    end

    local maxLevel = 0
    for _, bucket in ipairs(LEVEL_BUCKETS) do
        if levelCounts[bucket.key] > maxLevel then maxLevel = levelCounts[bucket.key] end
    end
    local levels = {}
    for _, bucket in ipairs(LEVEL_BUCKETS) do
        local c = levelCounts[bucket.key]
        levels[#levels + 1] = {
            key = bucket.key,
            label = bucket.label,
            min = bucket.min,
            max = bucket.max,
            count = c,
            percent = calcStatsPercent(c, totalInScope),
            ratio = maxLevel > 0 and (c / maxLevel) or 0,
        }
    end

    local maxRank = 0
    for _, r in ipairs(knownRanks) do
        local c = rankCounts[r.key] or 0
        if c > maxRank then maxRank = c end
    end
    local ranks = {}
    for _, r in ipairs(knownRanks) do
        local c = rankCounts[r.key] or 0
        ranks[#ranks + 1] = {
            key = r.key,
            index = r.index,
            name = r.name,
            count = c,
            percent = calcStatsPercent(c, totalInScope),
            ratio = maxRank > 0 and (c / maxRank) or 0,
        }
    end

    return {
        scope = activeScope,
        total = totalInScope,
        loaded = #rosterData,
        scanTotal = scanTotal,
        scanComplete = scanComplete,
        classes = classes,
        levels = levels,
        ranks = ranks,
    }
end

function Roster:GetScanStatus()
    return {
        complete = scanComplete,
        loaded = #rosterData,
        total = scanTotal,
    }
end

function Roster:GetStatistics(scope)
    return ComputeRosterStats(scope or statsScope)
end

function Roster:GetOnlineMembersCached(limit)
    local maxItems = tonumber(limit) or 8
    local source = getReadOnlyRosterSource()
    local total = #source
    local online = {}
    for _, member in ipairs(source) do
        if type(member) == 'table' and member.isOnline then
            online[#online + 1] = {
                name = member.displayName or member.fullName or member.name or '',
                level = tonumber(member.level) or 0,
                classFile = member.classFile,
                zone = member.zone or '',
                rank = member.rank or '',
            }
        end
    end
    table.sort(online, function(a, b)
        if a.level ~= b.level then return a.level > b.level end
        return tostring(a.name or '') < tostring(b.name or '')
    end)
    local out = {}
    for i = 1, math.min(#online, maxItems) do
        out[i] = online[i]
    end
    return #online, total, out
end

local function applyStatsDrilldown(drill)
    statsDrilldown = drill
    if rosterFrame and type(rosterFrame.showRosterTab) == 'function' then
        rosterFrame.showRosterTab()
    end
    Roster:Render()
end

local function createStatBarRow(parent, width, height, withSwatch)
    local colors = OldKraken.UIStyle and OldKraken.UIStyle.Colors or {}
    local row = CreateFrame('Button', nil, parent)
    row:SetSize(width, height)
    if type(row.RegisterForClicks) == 'function' then row:RegisterForClicks('LeftButtonUp') end

    local hoverBg = row:CreateTexture(nil, 'BACKGROUND')
    hoverBg:SetAllPoints(row)
    local hi = colors.hover or {1, 1, 1, 0.06}
    hoverBg:SetColorTexture(hi[1], hi[2], hi[3], hi[4] or 0.06)
    hoverBg:Hide()
    row.hoverBg = hoverBg

    local labelX = 8
    if withSwatch then
        local swatch = row:CreateTexture(nil, 'ARTWORK')
        swatch:SetSize(8, 12)
        swatch:SetPoint('TOPLEFT', row, 'TOPLEFT', 8, -5)
        row.swatch = swatch
        labelX = 22
    end

    local nameText = row:CreateFontString(nil, 'OVERLAY', 'GameFontHighlightSmall')
    nameText:SetPoint('TOPLEFT', row, 'TOPLEFT', labelX, -4)
    nameText:SetSize(width - labelX - 78, 15)
    nameText:SetJustifyH('LEFT')
    if nameText.SetWordWrap then nameText:SetWordWrap(false) end
    if OldKraken.UIStyle and OldKraken.UIStyle.Font then OldKraken.UIStyle.Font(nameText, 12, false) end
    row.nameText = nameText

    local countText = row:CreateFontString(nil, 'OVERLAY', 'GameFontHighlightSmall')
    countText:SetPoint('TOPRIGHT', row, 'TOPRIGHT', -8, -4)
    countText:SetSize(72, 15)
    countText:SetJustifyH('RIGHT')
    if OldKraken.UIStyle and OldKraken.UIStyle.Font then OldKraken.UIStyle.Font(countText, 11, false) end
    local muted = colors.mutedText or {0.63, 0.67, 0.73}
    countText:SetTextColor(muted[1], muted[2], muted[3])
    row.countText = countText

    local track = row:CreateTexture(nil, 'ARTWORK')
    track:SetPoint('BOTTOMLEFT', row, 'BOTTOMLEFT', 8, 5)
    track:SetSize(width - 16, 4)
    track:SetColorTexture(0.14, 0.17, 0.22, 0.9)
    row.track = track

    local fill = row:CreateTexture(nil, 'OVERLAY')
    fill:SetPoint('TOPLEFT', track, 'TOPLEFT', 0, 0)
    fill:SetHeight(4)
    fill:SetWidth(1)
    local accent = colors.brandGold or {0.88, 0.69, 0.32}
    fill:SetColorTexture(accent[1], accent[2], accent[3], 0.92)
    row.fill = fill
    row.barMaxWidth = width - 16

    row:SetScript('OnEnter', function(self) if self.hoverBg then self.hoverBg:Show() end end)
    row:SetScript('OnLeave', function(self) if self.hoverBg then self.hoverBg:Hide() end end)
    return row
end

local function createStatsCard(parent, titleText, x)
    local colors = OldKraken.UIStyle and OldKraken.UIStyle.Colors or {}
    local card = createStatsPanelFrame(parent, 'panelEdge')
    card:SetSize(292, 501)
    card:SetPoint('TOPLEFT', parent, 'TOPLEFT', x, -60)

    local title = card:CreateFontString(nil, 'OVERLAY', 'GameFontNormal')
    title:SetPoint('TOPLEFT', card, 'TOPLEFT', 12, -10)
    if OldKraken.UIStyle and OldKraken.UIStyle.Font then OldKraken.UIStyle.Font(title, 13, true) end
    local gold = colors.brandGold or {0.88, 0.69, 0.32}
    title:SetTextColor(gold[1], gold[2], gold[3])
    title:SetText(titleText)
    card.title = title

    local div = card:CreateTexture(nil, 'ARTWORK')
    div:SetPoint('TOPLEFT', card, 'TOPLEFT', 1, -34)
    div:SetPoint('TOPRIGHT', card, 'TOPRIGHT', -1, -34)
    div:SetHeight(1)
    local divCol = colors.divider or {0.20, 0.23, 0.29, 0.85}
    div:SetColorTexture(divCol[1], divCol[2], divCol[3], divCol[4] or 0.85)
    card.divider = div
    card.rows = {}
    return card
end

local function renderStatsPanel()
    if not statsPanel then return end
    local t0 = OldKraken and OldKraken.perfEnabled and type(debugprofilestop) == 'function' and debugprofilestop() or nil
    local stats = ComputeRosterStats(statsScope)
    statsDirty = false
    statsPanel.lastStats = stats
    statsPanel.lastScope = stats.scope

    if statsPanel.scopeAllChip and type(statsPanel.scopeAllChip.SetActive) == 'function' then
        statsPanel.scopeAllChip:SetActive(stats.scope == 'all')
    end
    if statsPanel.scopeOnlineChip and type(statsPanel.scopeOnlineChip.SetActive) == 'function' then
        statsPanel.scopeOnlineChip:SetActive(stats.scope == 'online')
    end

    local colors = OldKraken.UIStyle and OldKraken.UIStyle.Colors or {}
    local amber = {0.96, 0.72, 0.28}

    if statsPanel.scanIndicator then
        if stats.scanComplete then
            statsPanel.scanIndicator:Hide()
        else
            statsPanel.scanIndicator:SetText(string.format(T('Скан: неповний (%d/%d)'), stats.loaded, stats.scanTotal))
            statsPanel.scanIndicator:SetTextColor(amber[1], amber[2], amber[3])
            statsPanel.scanIndicator:Show()
        end
    end

    local showWarning = not stats.scanComplete
    if statsPanel.warningBanner then
        statsPanel.warningBanner:SetShown(showWarning)
        if showWarning and statsPanel.warningText then
            if stats.scanTotal == 0 or stats.loaded == 0 then
                statsPanel.warningText:SetText(T('Ростер ще не завантажено (0 записів). Натисніть «Оновити» або зачекайте відповіді сервера.'))
            else
                statsPanel.warningText:SetText(string.format(T('Скан ростера неповний: завантажено %d з %d записів.'), stats.loaded, stats.scanTotal))
            end
        end
    end

    local cardsY = showWarning and -96 or -60
    local cardsH = 561 + cardsY
    for idx, card in ipairs({statsPanel.classCard, statsPanel.levelCard, statsPanel.rankCard}) do
        if card then
            card:ClearAllPoints()
            card:SetPoint('TOPLEFT', statsPanel, 'TOPLEFT', (idx - 1) * 304, cardsY)
            card:SetSize(292, cardsH)
        end
    end

    local scopeText = stats.scope == 'online' and T('Тільки онлайн') or T('Увесь ростер')
    local defaultBar = {0.36, 0.62, 0.94}

    -- 1. Classes card
    local classCard = statsPanel.classCard
    if classCard then
        for i, item in ipairs(stats.classes) do
            local row = classCard.rows[i]
            if row then
                local cc = RAID_CLASS_COLORS and RAID_CLASS_COLORS[item.token]
                local r, g, b = cc and cc.r or defaultBar[1], cc and cc.g or defaultBar[2], cc and cc.b or defaultBar[3]
                if row.swatch then row.swatch:SetColorTexture(r, g, b, 1) end
                row.nameText:SetText(item.name)
                row.nameText:SetTextColor(r, g, b)
                row.countText:SetText(string.format('%d (%d%%)', item.count, item.percent))
                if item.ratio > 0 then
                    row.fill:SetWidth(math.max(2, math.floor(row.barMaxWidth * item.ratio + 0.5)))
                    row.fill:SetColorTexture(r, g, b, 0.9)
                    row.fill:Show()
                else
                    row.fill:Hide()
                end
                row.itemData = item
                row:Show()
            end
        end
    end

    -- 2. Levels card
    local levelCard = statsPanel.levelCard
    if levelCard then
        local textCol = colors.text or {0.93, 0.94, 0.96}
        local lvlBar = colors.brandGold or {0.88, 0.69, 0.32}
        for i, item in ipairs(stats.levels) do
            local row = levelCard.rows[i]
            if row then
                row.nameText:SetText(item.label)
                row.nameText:SetTextColor(textCol[1], textCol[2], textCol[3])
                row.countText:SetText(string.format('%d (%d%%)', item.count, item.percent))
                if item.ratio > 0 then
                    row.fill:SetWidth(math.max(2, math.floor(row.barMaxWidth * item.ratio + 0.5)))
                    row.fill:SetColorTexture(lvlBar[1], lvlBar[2], lvlBar[3], 0.9)
                    row.fill:Show()
                else
                    row.fill:Hide()
                end
                row.itemData = item
                row:Show()
            end
        end
    end

    -- 3. Guild ranks card (scrollable)
    local rankCard = statsPanel.rankCard
    if rankCard then
        local ranks = stats.ranks
        if rankCard.emptyText then
            rankCard.emptyText:SetShown(#ranks == 0)
        end
        local rowH = 34
        if rankCard.content then
            rankCard.content:SetHeight(math.max(1, #ranks * rowH))
        end
        local textCol = colors.text or {0.93, 0.94, 0.96}
        for i, item in ipairs(ranks) do
            local row = rankCard.rows[i]
            if not row then
                row = createStatBarRow(rankCard.content, 266, rowH, false)
                row:SetPoint('TOPLEFT', rankCard.content, 'TOPLEFT', 4, -((i - 1) * rowH))
                row:SetScript('OnClick', function(self)
                    local d = self.itemData
                    if not d then return end
                    applyStatsDrilldown({
                        kind = 'rank',
                        rank = d.key,
                        status = statsScope,
                        label = string.format('%s · %s', d.name, statsScope == 'online' and T('Тільки онлайн') or T('Увесь ростер')),
                    })
                end)
                rankCard.rows[i] = row
            end
            row.nameText:SetText(item.name)
            row.nameText:SetTextColor(textCol[1], textCol[2], textCol[3])
            row.countText:SetText(string.format('%d (%d%%)', item.count, item.percent))
            if item.ratio > 0 then
                row.fill:SetWidth(math.max(2, math.floor(row.barMaxWidth * item.ratio + 0.5)))
                row.fill:SetColorTexture(defaultBar[1], defaultBar[2], defaultBar[3], 0.9)
                row.fill:Show()
            else
                row.fill:Hide()
            end
            row.itemData = item
            row:Show()
        end
        for i = #ranks + 1, #rankCard.rows do
            rankCard.rows[i].itemData = nil
            rankCard.rows[i]:Hide()
        end
        if rankCard.scroll and rankCard.scroll.UpdateScrollChildRect then
            rankCard.scroll:UpdateScrollChildRect()
        end
    end

    if t0 and OldKraken.PerfRecord then
        OldKraken:PerfRecord('roster.stats', debugprofilestop() - t0, #rosterData)
    end
end

local function createStatsPanel(hostFrame)
    if statsPanel then return statsPanel end
    local colors = OldKraken.UIStyle and OldKraken.UIStyle.Colors or {}
    local muted = colors.mutedText or {0.63, 0.67, 0.73}
    local p = CreateFrame('Frame', 'OldKrakenRosterStatsEmbedded', hostFrame)
    p:SetPoint('TOPLEFT', hostFrame, 'TOPLEFT', 0, -46)
    p:SetSize(900, 561)
    if p.SetFrameLevel and hostFrame.GetFrameLevel then
        p:SetFrameLevel((hostFrame:GetFrameLevel() or 1) + 10)
    end
    p:EnableMouse(true)
    if p.CreateTexture then
        local bg = p:CreateTexture(nil, 'BACKGROUND')
        bg:SetAllPoints(p)
        local c = colors.window
        if bg.SetColorTexture then
            bg:SetColorTexture(c and c[1] or 0.025, c and c[2] or 0.035, c and c[3] or 0.055, 1)
        end
    end

    OldKraken.UIStyle.Panel(p, 0, 0, 900, 52)

    if OldKraken.UIStyle.Chip then
        local scopeAllChip = OldKraken.UIStyle.Chip(p, T('Увесь ростер'), {rounded = true, width = 122, height = 26, center = true})
        scopeAllChip:SetPoint('TOPLEFT', p, 'TOPLEFT', 12, -13)
        scopeAllChip:SetActive(statsScope == 'all')
        scopeAllChip:SetScript('OnClick', function()
            if statsScope ~= 'all' then
                statsScope = 'all'
                renderStatsPanel()
            end
        end)
        p.scopeAllChip = scopeAllChip

        local scopeOnlineChip = OldKraken.UIStyle.Chip(p, T('Тільки онлайн'), {rounded = true, width = 122, height = 26, center = true})
        scopeOnlineChip:SetPoint('TOPLEFT', scopeAllChip, 'TOPRIGHT', 8, 0)
        scopeOnlineChip:SetActive(statsScope == 'online')
        scopeOnlineChip:SetScript('OnClick', function()
            if statsScope ~= 'online' then
                statsScope = 'online'
                renderStatsPanel()
            end
        end)
        p.scopeOnlineChip = scopeOnlineChip
    end

    local scanIndicator = p:CreateFontString(nil, 'OVERLAY', 'GameFontHighlightSmall')
    scanIndicator:SetPoint('TOPRIGHT', p, 'TOPRIGHT', -14, -10)
    scanIndicator:SetJustifyH('RIGHT')
    if OldKraken.UIStyle.Font then OldKraken.UIStyle.Font(scanIndicator, 12, true) end
    p.scanIndicator = scanIndicator

    local warningBanner = createStatsPanelFrame(p, 'buttonEdge')
    warningBanner:SetPoint('TOPLEFT', p, 'TOPLEFT', 0, -58)
    warningBanner:SetSize(900, 32)
    if warningBanner.fill then
        warningBanner.fill:SetColorTexture(0.20, 0.14, 0.04, 0.92)
    end
    local warningText = warningBanner:CreateFontString(nil, 'OVERLAY', 'GameFontHighlightSmall')
    warningText:SetPoint('LEFT', warningBanner, 'LEFT', 12, 0)
    warningText:SetPoint('RIGHT', warningBanner, 'RIGHT', -116, 0)
    warningText:SetJustifyH('LEFT')
    if OldKraken.UIStyle.Font then OldKraken.UIStyle.Font(warningText, 12, false) end
    warningText:SetTextColor(0.98, 0.80, 0.36)
    p.warningText = warningText

    local refreshButton = CreateFrame('Button', 'OldKrakenRosterStatsRefreshButton', warningBanner, 'UIPanelButtonTemplate')
    OldKraken.UIStyle.Button(refreshButton, nil, {rounded = true})
    refreshButton:SetSize(96, 22)
    refreshButton:SetPoint('RIGHT', warningBanner, 'RIGHT', -10, 0)
    refreshButton:SetText(T('Оновити'))
    refreshButton:SetScript('OnClick', function()
        Roster:RequestUpdate()
    end)
    p.refreshButton = refreshButton
    warningBanner:Hide()
    p.warningBanner = warningBanner

    local classCard = createStatsCard(p, T('Класи'), 0)
    for i = 1, #CLASS_ORDER do
        local row = createStatBarRow(classCard, 276, 36, true)
        row:SetPoint('TOPLEFT', classCard, 'TOPLEFT', 8, -(40 + (i - 1) * 38))
        row:SetScript('OnClick', function(self)
            local d = self.itemData
            if not d then return end
            applyStatsDrilldown({
                kind = 'class',
                class = d.token,
                status = statsScope,
                label = string.format('%s · %s', d.name, statsScope == 'online' and T('Тільки онлайн') or T('Увесь ростер')),
            })
        end)
        classCard.rows[i] = row
    end
    p.classCard = classCard

    local levelCard = createStatsCard(p, T('Рівні'), 304)
    for i = 1, #LEVEL_BUCKETS do
        local row = createStatBarRow(levelCard, 276, 36, false)
        row:SetPoint('TOPLEFT', levelCard, 'TOPLEFT', 8, -(40 + (i - 1) * 38))
        row:SetScript('OnClick', function(self)
            local d = self.itemData
            if not d then return end
            applyStatsDrilldown({
                kind = 'level',
                minLevel = d.min,
                maxLevel = d.max,
                status = statsScope,
                label = string.format('%s %s · %s', T('Рівень'), d.label, statsScope == 'online' and T('Тільки онлайн') or T('Увесь ростер')),
            })
        end)
        levelCard.rows[i] = row
    end
    p.levelCard = levelCard

    local rankCard = createStatsCard(p, T('Ранги гільдії'), 608)
    local rankScroll = CreateFrame('ScrollFrame', 'OldKrakenRosterStatsRanksScroll', rankCard, 'UIPanelScrollFrameTemplate')
    rankScroll:SetPoint('TOPLEFT', rankCard, 'TOPLEFT', 4, -38)
    rankScroll:SetPoint('BOTTOMRIGHT', rankCard, 'BOTTOMRIGHT', -6, 6)
    rankScroll:EnableMouseWheel(true)
    if rankScroll.SetClipsChildren then pcall(rankScroll.SetClipsChildren, rankScroll, true) end
    if OldKraken.UIStyle.ScrollBar then OldKraken.UIStyle.ScrollBar(rankScroll, {inside = true, autoHide = true}) end
    local rankContent = CreateFrame('Frame', nil, rankScroll)
    rankContent:SetSize(268, 1)
    rankScroll:SetScrollChild(rankContent)
    rankScroll:SetScript('OnMouseWheel', function(self, delta)
        local cur = self:GetVerticalScroll()
        local maxV = math.max(0, rankContent:GetHeight() - self:GetHeight())
        self:SetVerticalScroll(math.max(0, math.min(maxV, cur - delta * 68)))
    end)
    rankCard.scroll = rankScroll
    rankCard.content = rankContent

    local rankEmpty = rankCard:CreateFontString(nil, 'OVERLAY', 'GameFontHighlightSmall')
    rankEmpty:SetPoint('CENTER', rankScroll, 'CENTER', 0, 0)
    if OldKraken.UIStyle.Font then OldKraken.UIStyle.Font(rankEmpty, 12, false) end
    rankEmpty:SetTextColor(muted[1], muted[2], muted[3])
    rankEmpty:SetText(T('Немає даних'))
    rankEmpty:Hide()
    rankCard.emptyText = rankEmpty
    p.rankCard = rankCard

    p:Hide()
    statsPanel = p
    return p
end

local function UpdateFilterButtonLabels()
    if not rosterFrame then
        return
    end

    local effectiveStatus = (statsDrilldown and statsDrilldown.status) or settings.status
    local effectiveClass = statsDrilldown and (statsDrilldown.class or 'ALL') or settings.class
    local effectiveRank = statsDrilldown and (statsDrilldown.rank or 'all') or rankFilter
    local effectiveMinLvl = statsDrilldown and statsDrilldown.minLevel or minLevelFilter
    local effectiveMaxLvl = statsDrilldown and statsDrilldown.maxLevel or maxLevelFilter

    UIDropDownMenu_SetText(rosterFrame.statusDropdown, T("Статус: ") .. (STATUS_LABELS[effectiveStatus] or T("усі")))
    UIDropDownMenu_SetText(
        rosterFrame.classDropdown,
        effectiveClass == "ALL" and T("Клас: усі") or (T("Клас: ") .. ClassLabel(effectiveClass))
    )
    UIDropDownMenu_SetText(rosterFrame.addonFilter, AddonFilterLabel(addonFilter))
    if rosterFrame.rankDropdown then
        UIDropDownMenu_SetText(rosterFrame.rankDropdown, RankFilterLabel(effectiveRank))
    end
    if rosterFrame.inactivityDropdown then
        UIDropDownMenu_SetText(rosterFrame.inactivityDropdown, InactivityFilterLabel(inactivityFilter))
    end
    if rosterFrame.sortDropdown then
        UIDropDownMenu_SetText(rosterFrame.sortDropdown, SortModeLabel())
    end
    local colors = OldKraken.UIStyle and OldKraken.UIStyle.Colors or {}
    local gold = colors.brandGold or {0.88, 0.69, 0.32}
    local normalText = colors.text or {0.93, 0.94, 0.96}
    local mutedText = colors.mutedText or {0.63, 0.67, 0.73}
    local extActive = (effectiveRank ~= 'all') or (effectiveMinLvl ~= nil) or (effectiveMaxLvl ~= nil) or (inactivityFilter ~= 'all') or (settings and settings.sort == 'lastOnline')
    if rosterFrame.filtersButton then
        local lbl = type(rosterFrame.filtersButton.GetFontString) == 'function' and rosterFrame.filtersButton:GetFontString()
        if lbl and type(lbl.SetTextColor) == 'function' then
            local c = extActive and gold or normalText
            lbl:SetTextColor(c[1], c[2], c[3])
        end
    end
    if rosterFrame.resetButton then
        local anyFilter = extActive
            or (statsDrilldown ~= nil)
            or (settings and ((settings.search or '') ~= '' or effectiveStatus ~= 'all' or effectiveClass ~= 'ALL'))
            or addonFilter ~= 'all'
        local lbl = type(rosterFrame.resetButton.GetFontString) == 'function' and rosterFrame.resetButton:GetFontString()
        if lbl and type(lbl.SetTextColor) == 'function' then
            local c = anyFilter and gold or mutedText
            lbl:SetTextColor(c[1], c[2], c[3])
        end
    end
    if rosterFrame.searchHint then
        local focused = rosterFrame.searchBox and type(rosterFrame.searchBox.HasFocus) == "function" and rosterFrame.searchBox:HasFocus()
        rosterFrame.searchHint:SetShown(not focused and (settings.search or "") == "")
    end
end

local function MatchesFilters(member)
    local query = utf8Lower(settings.search or "")
    if query ~= "" then
        local hit = string.find(member.nameLower or "", query, 1, true)
            or string.find(member.zoneLower or "", query, 1, true)
            or string.find(member.rankLower or "", query, 1, true)
            or string.find(member.publicNoteLower or "", query, 1, true)
        if not hit then
            return false
        end
    end

    local effectiveStatus = (statsDrilldown and statsDrilldown.status) or settings.status
    if effectiveStatus == "online" and not member.isOnline then
        return false
    elseif effectiveStatus == "offline" and member.isOnline then
        return false
    end

    local effectiveClass = statsDrilldown and (statsDrilldown.class or "ALL") or settings.class
    if effectiveClass ~= "ALL" and member.classFile ~= effectiveClass then
        return false
    end

    local effectiveRank = statsDrilldown and statsDrilldown.rank or (rankFilter ~= 'all' and rankFilter or nil)
    if effectiveRank then
        local memberRankKey = member.rankIndex ~= nil and ('i:' .. tostring(member.rankIndex)) or (member.rank and ('n:' .. member.rank) or nil)
        if memberRankKey ~= effectiveRank then
            return false
        end
    end

    local effectiveMinLvl = statsDrilldown and statsDrilldown.minLevel or minLevelFilter
    local effectiveMaxLvl = statsDrilldown and statsDrilldown.maxLevel or maxLevelFilter
    if effectiveMinLvl and (tonumber(member.level) or 0) < effectiveMinLvl then
        return false
    end
    if effectiveMaxLvl and (tonumber(member.level) or 0) > effectiveMaxLvl then
        return false
    end

    if inactivityFilter ~= 'all' then
        if member.isOnline or not matchesInactivityFilter(member.lastOnline, inactivityFilter) then
            return false
        end
    end

    if addonFilter ~= 'all' then
        if addonFilter:sub(1, 4) == 'ver:' then
            if IsAlphaVersionFilterEnabled() and GetAddonVersion(member.name) ~= addonFilter:sub(5) then return false end
        else
            local installed = HasAddon(member.name)
            if addonFilter == 'yes' and not installed then return false end
            if addonFilter == 'unknown' and installed then return false end
        end
    end
    return true
end

local function SortMembers(a, b)
    if a.isOnline ~= b.isOnline then
        return a.isOnline
    end

    local key, asc = settings.sort, settings.ascending
    local left, right

    if key == "name" then
        left = a.nameLower or string.lower(a.name or "")
        right = b.nameLower or string.lower(b.name or "")
    elseif key == "class" then
        left = a.class or a.classFile or ""
        right = b.class or b.classFile or ""
    elseif key == "rank" then
        left = a.rankIndex or 0
        right = b.rankIndex or 0
    elseif key == "lastOnline" then
        local aa, bb = a.lastOnline, b.lastOnline
        if (aa ~= nil) ~= (bb ~= nil) then return aa ~= nil end
        if aa and bb then
            local av, bv = aa.years, bb.years
            if av == bv then av, bv = aa.months, bb.months end
            if av == bv then av, bv = aa.days, bb.days end
            if av == bv then av, bv = aa.hours, bb.hours end
            if av ~= bv then
                if asc then return av < bv end
                return av > bv
            end
        end
        return (a.nameLower or string.lower(a.name or "")) < (b.nameLower or string.lower(b.name or ""))
    elseif key == "zone" then
        if not a.isOnline then
            local aa, bb = a.lastOnline, b.lastOnline
            if (aa ~= nil) ~= (bb ~= nil) then return aa ~= nil end
            if aa and bb then
                local av, bv = aa.years, bb.years
                if av == bv then av, bv = aa.months, bb.months end
                if av == bv then av, bv = aa.days, bb.days end
                if av == bv then av, bv = aa.hours, bb.hours end
                if av ~= bv then
                    if asc then return av < bv end
                    return av > bv
                end
            end
        end
        left = a.zoneLower or string.lower(a.zone or "")
        right = b.zoneLower or string.lower(b.zone or "")
    else
        left = a.level or 0
        right = b.level or 0
    end

    if left == right then
        return (a.nameLower or string.lower(a.name or "")) < (b.nameLower or string.lower(b.name or ""))
    end

    if asc then
        return left < right
    end
    return left > right
end

local function CreateColumnHeader(parent, label, key, x, width)
    local colors = OldKraken.UIStyle.Colors or {}
    local muted = colors.mutedText or {0.63, 0.67, 0.73}
    local gold = colors.brandGold or {0.88, 0.69, 0.32, 1}
    local button = CreateFrame("Button", nil, parent)
    button:SetSize(width, 32)
    button:SetPoint("TOPLEFT", parent, "TOPLEFT", x, -123)
    local text = button:CreateFontString(nil, "OVERLAY", "GameFontNormalSmall")
    text:SetPoint("LEFT", button, "LEFT", 0, 0)
    text:SetJustifyH("LEFT")
    if OldKraken.UIStyle.Font then OldKraken.UIStyle.Font(text, 12, false) end
    text:SetTextColor(muted[1], muted[2], muted[3])
    text:SetText(label)
    button.label = text
    button.sortKey = key
    if key then
        local arrow = CreateFrame("Frame", nil, button)
        arrow:SetSize(8, 6)
        arrow:SetPoint("LEFT", text, "RIGHT", 5, 0)
        arrow.bars = {}
        for idx = 1, 3 do
            local bar = arrow:CreateTexture(nil, "OVERLAY")
            bar:SetColorTexture(gold[1], gold[2], gold[3], 1)
            arrow.bars[idx] = bar
        end
        arrow:Hide()
        button.sortArrow = arrow
        button:SetScript("OnClick", function()
            statsDrilldown = nil
            if settings.sort == key then
                settings.ascending = not settings.ascending
            else
                settings.sort = key
                settings.ascending = true
            end
            Roster:Render()
        end)
    else
        button:EnableMouse(false)
    end
    if type(parent.columnHeaders) ~= 'table' then parent.columnHeaders = {} end
    parent.columnHeaders[#parent.columnHeaders + 1] = button
    return button
end

local function UpdateSortHeaders()
    if not rosterFrame or not rosterFrame.columnHeaders then return end
    local colors = OldKraken.UIStyle.Colors or {}
    local muted = colors.mutedText or {0.63, 0.67, 0.73}
    local gold = colors.brandGold or {0.88, 0.69, 0.32, 1}
    for _, btn in ipairs(rosterFrame.columnHeaders) do
        local active = btn.sortKey and btn.sortKey == settings.sort
        if btn.label then
            local c = active and gold or muted
            btn.label:SetTextColor(c[1], c[2], c[3])
        end
        if type(btn.sortArrow) == 'table' then
            btn.sortArrow:SetShown(active)
            if active then
                local widths = settings.ascending and {1, 3, 5} or {5, 3, 1}
                local offsets = {2, 0, -2}
                for idx = 1, 3 do
                    local bar = btn.sortArrow.bars[idx]
                    bar:SetSize(widths[idx], 1)
                    bar:ClearAllPoints()
                    bar:SetPoint("CENTER", btn.sortArrow, "CENTER", 0, offsets[idx])
                end
            end
        end
    end
end

local function CreateStatChip(parent, x, width)
    if OldKraken.UIStyle.Chip then
        local chip = OldKraken.UIStyle.Chip(parent, "", {width = width, height = 26, center = true, rounded = true})
        chip:SetPoint("TOPLEFT", parent, "TOPLEFT", x, 0)
        chip:EnableMouse(false)
        return chip
    end
    local chip = CreateFrame("Frame", nil, parent)
    chip:SetSize(width, 30)
    chip:SetPoint("TOPLEFT", parent, "TOPLEFT", x, 0)
    chip.label = chip:CreateFontString(nil, "OVERLAY", "GameFontHighlightSmall")
    chip.label:SetPoint("CENTER", chip, "CENTER", 0, 0)
    function chip:SetLabel(value) self.label:SetText(value or "") end
    return chip
end

local function CreateRosterWindow(parent)
    if rosterFrame then
        return rosterFrame
    end
    if not GetSettings() then
        settings = { status = "all", sort = "level", ascending = true, class = "ALL", search = "" }
    end

    local frame
    if parent then
        frame = CreateFrame("Frame", "OldKrakenRosterFrame", parent)
    else
        frame = CreateFrame("Frame", "OldKrakenRosterFrame", UIParent, "BasicFrameTemplateWithInset")
    end
    if not parent then table.insert(UISpecialFrames, "OldKrakenRosterFrame") end
    frame:SetSize(900, 607)
    frame:SetPoint("CENTER", parent or UIParent, "CENTER")
    frame:SetMovable(not parent)
    frame:EnableMouse(true)
    if not parent then
        frame:RegisterForDrag("LeftButton")
        frame:SetScript("OnDragStart", frame.StartMoving)
        frame:SetScript("OnDragStop", frame.StopMovingOrSizing)
    end
    frame:SetClampedToScreen(true)
    if not parent then OldKraken.UIStyle.Window(frame) end
    -- Filter bar panel (height 60) and table panel (height 485)
    OldKraken.UIStyle.Panel(frame, 0, -46, 900, 60)
    OldKraken.UIStyle.Panel(frame, 0, -122, 900, 485)
    frame:Hide()

    if OldKraken.BindGuildTitle then OldKraken.BindGuildTitle(frame, T('Реєстр гільдії')) end

    frame.shownChip = CreateStatChip(frame, 0, 94)
    frame.shownChip:ClearAllPoints()
    frame.shownChip:SetPoint("TOPRIGHT", frame, "TOPRIGHT", 0, 0)

    frame.onlineChip = CreateStatChip(frame, 0, 90)
    frame.onlineChip:ClearAllPoints()
    frame.onlineChip:SetPoint("TOPRIGHT", frame.shownChip, "TOPLEFT", -8, 0)

    frame.totalChip = CreateStatChip(frame, 0, 111)
    frame.totalChip:ClearAllPoints()
    frame.totalChip:SetPoint("TOPRIGHT", frame.onlineChip, "TOPLEFT", -8, 0)

    if OldKraken.UIStyle and OldKraken.UIStyle.Chip then
        local rosterSubTab = OldKraken.UIStyle.Chip(frame, T("Склад гільдії"), {rounded = true, width = 100, height = 26, center = true})
        rosterSubTab:SetPoint("TOPLEFT", frame, "TOPLEFT", 160, 0)
        rosterSubTab:SetActive(true)

        local statsSubTab = OldKraken.UIStyle.Chip(frame, T("Статистика"), {rounded = true, width = 90, height = 26, center = true})
        statsSubTab:SetPoint("TOPLEFT", rosterSubTab, "TOPRIGHT", 8, 0)
        statsSubTab:SetActive(false)

        local hasHistory = OldKraken.GuildRosterHistory and type(OldKraken.GuildRosterHistory.CreateEmbedded) == "function"
        local historySubTab
        if hasHistory then
            historySubTab = OldKraken.UIStyle.Chip(frame, T("Журнал змін"), {rounded = true, width = 98, height = 26, center = true})
            historySubTab:SetPoint("TOPLEFT", statsSubTab, "TOPRIGHT", 8, 0)
            historySubTab:SetActive(false)
        end

        local function showRosterTab()
            if CloseMemberProfile then CloseMemberProfile() end
            if frame.historyPanel then frame.historyPanel:Hide() end
            if frame.statsPanel then frame.statsPanel:Hide() end
            if frame.massRankPanel then frame.massRankPanel:Hide() end
            rosterSubTab:SetActive(true)
            if historySubTab then historySubTab:SetActive(false) end
            statsSubTab:SetActive(false)
            if frame.massRankSubTab then frame.massRankSubTab:SetActive(false) end
        end
        local function showHistoryTab(skipRequest)
            if CloseMemberProfile then CloseMemberProfile() end
            if frame.filtersPopover then frame.filtersPopover:Hide() end
            if frame.statsPanel then frame.statsPanel:Hide() end
            if frame.massRankPanel then frame.massRankPanel:Hide() end
            if frame.historyPanel then
                frame.historyPanel:Show()
                if skipRequest ~= true then
                    OldKraken.GuildRosterHistory:RequestLog()
                end
                OldKraken.GuildRosterHistory:RenderUI()
            end
            rosterSubTab:SetActive(false)
            if historySubTab then historySubTab:SetActive(true) end
            statsSubTab:SetActive(false)
            if frame.massRankSubTab then frame.massRankSubTab:SetActive(false) end
        end
        local function showStatsTab()
            if CloseMemberProfile then CloseMemberProfile() end
            if frame.filtersPopover then frame.filtersPopover:Hide() end
            if frame.historyPanel then frame.historyPanel:Hide() end
            if frame.massRankPanel then frame.massRankPanel:Hide() end
            if not frame.statsPanel then
                frame.statsPanel = createStatsPanel(frame)
            end
            frame.statsPanel:Show()
            if statsDirty or frame.statsPanel.lastScope ~= statsScope or not frame.statsPanel.lastStats then
                renderStatsPanel()
            end
            rosterSubTab:SetActive(false)
            if historySubTab then historySubTab:SetActive(false) end
            statsSubTab:SetActive(true)
            if frame.massRankSubTab then frame.massRankSubTab:SetActive(false) end
        end

        if hasHistory then
            frame.historyPanel = OldKraken.GuildRosterHistory:CreateEmbedded(frame, function() showHistoryTab(false) end)
            historySubTab:SetScript("OnClick", function() showHistoryTab(false) end)
            frame.historySubTab = historySubTab
        end
        rosterSubTab:SetScript("OnClick", showRosterTab)
        statsSubTab:SetScript("OnClick", showStatsTab)
        frame.rosterSubTab = rosterSubTab
        frame.statsSubTab = statsSubTab

        local massRankSubTab = OldKraken.UIStyle.Chip(frame, T("Масові ранги"), {rounded = true, width = 100, height = 26, center = true})
        if type(massRankSubTab) == 'table' then
            massRankSubTab:SetPoint("TOPLEFT", historySubTab or statsSubTab, "TOPRIGHT", 8, 0)
            if type(massRankSubTab.SetActive) == 'function' then massRankSubTab:SetActive(false) end
            local function showMassRankTab()
                if CloseMemberProfile then CloseMemberProfile() end
                if frame.filtersPopover then frame.filtersPopover:Hide() end
                if frame.historyPanel then frame.historyPanel:Hide() end
                if frame.statsPanel then frame.statsPanel:Hide() end
                if not frame.massRankPanel then
                    frame.massRankPanel = createMassRankPanel(frame)
                end
                frame.massRankPanel:Show()
                renderMassRankPanel()
                rosterSubTab:SetActive(false)
                if historySubTab then historySubTab:SetActive(false) end
                statsSubTab:SetActive(false)
                if type(massRankSubTab.SetActive) == 'function' then massRankSubTab:SetActive(true) end
            end
            massRankSubTab:SetScript("OnClick", showMassRankTab)
            if type(massRankSubTab.SetShown) == 'function' then
                massRankSubTab:SetShown(hasNativeGuildRankPermission('promote') or hasNativeGuildRankPermission('demote'))
            end
            frame.massRankSubTab = massRankSubTab
        end
        frame.showRosterTab = showRosterTab
        frame.showStatsTab = showStatsTab
        frame.showHistoryTab = showHistoryTab
    end

    local searchBox = CreateFrame("EditBox", "OldKrakenRosterSearchBox", frame, "InputBoxTemplate")
    OldKraken.UIStyle.Input(searchBox, {rounded = true})
    searchBox:SetSize(204, 32)
    searchBox:SetPoint("TOPLEFT", frame, "TOPLEFT", 13, -60)
    searchBox:SetAutoFocus(false)
    searchBox:SetTextInsets(10, 26, 0, 0)
    searchBox:SetText(settings.search or "")
    local searchHint = searchBox:CreateFontString(nil, "OVERLAY", "GameFontHighlightSmall")
    searchHint:SetPoint("LEFT", searchBox, "LEFT", 12, 0)
    searchHint:SetText(T("Ім'я, локація, ранг, нотатка..."))
    local muted = OldKraken.UIStyle.Colors and OldKraken.UIStyle.Colors.mutedText
    if muted then searchHint:SetTextColor(muted[1], muted[2], muted[3]) end
    searchHint:SetShown((settings.search or "") == "")
    frame.searchHint = searchHint
    local clearBtn = CreateFrame("Button", nil, searchBox)
    clearBtn:SetSize(20, 20)
    clearBtn:SetPoint("RIGHT", searchBox, "RIGHT", -5, 0)
    local clearText = clearBtn:CreateFontString(nil, "OVERLAY", "GameFontHighlightSmall")
    if OldKraken.UIStyle.Font then OldKraken.UIStyle.Font(clearText, 13, true) end
    clearText:SetPoint("CENTER", clearBtn, "CENTER", 0, 0)
    clearText:SetText("×")
    if muted then clearText:SetTextColor(muted[1], muted[2], muted[3]) end
    clearBtn.label = clearText
    clearBtn:SetScript("OnEnter", function()
        local active = OldKraken.UIStyle.Colors and OldKraken.UIStyle.Colors.text
        if active then clearText:SetTextColor(active[1], active[2], active[3]) end
    end)
    clearBtn:SetScript("OnLeave", function()
        if muted then clearText:SetTextColor(muted[1], muted[2], muted[3]) end
    end)
    clearBtn:SetShown((settings.search or "") ~= "")
    frame.searchClearButton = clearBtn
    searchBox:SetScript("OnEditFocusGained", function() if frame.searchHint then frame.searchHint:Hide() end end)
    searchBox:SetScript("OnEditFocusLost", function(self) if frame.searchHint then frame.searchHint:SetShown((self:GetText() or "") == "") end end)
    searchBox:SetScript("OnTextChanged", function(self)
        settings.search = self:GetText() or ""
        if frame.searchHint then
            local focused = type(self.HasFocus) == "function" and self:HasFocus()
            frame.searchHint:SetShown(not focused and settings.search == "")
        end
        if frame.searchClearButton then
            frame.searchClearButton:SetShown(settings.search ~= "")
        end
        Roster:Render()
    end)
    clearBtn:SetScript("OnClick", function()
        local prev = settings.search
        searchBox:SetText("")
        -- In WoW, SetText fires OnTextChanged synchronously; only sync/render here if it did not.
        if settings.search == prev and prev ~= "" then
            settings.search = ""
            if frame.searchHint then
                local focused = type(searchBox.HasFocus) == "function" and searchBox:HasFocus()
                frame.searchHint:SetShown(not focused)
            end
            clearBtn:Hide()
            Roster:Render()
        end
    end)
    searchBox:SetScript("OnEscapePressed", function(self) self:ClearFocus() end)
    frame.searchBox = searchBox

    local statusDropdown = CreateFrame("Frame", "OldKrakenRosterStatusDropdown", frame, "UIDropDownMenuTemplate")
    OldKraken.UIStyle.Dropdown(statusDropdown, {rounded = true})
    statusDropdown:SetPoint("TOPLEFT", frame, "TOPLEFT", 227 - 16, -58)
    UIDropDownMenu_SetWidth(statusDropdown, 128)
    UIDropDownMenu_JustifyText(statusDropdown, "LEFT")
    UIDropDownMenu_Initialize(statusDropdown, function(_, level)
        for _, value in ipairs({"all", "online", "offline"}) do
            local status = value
            local info = UIDropDownMenu_CreateInfo()
            info.text, info.value = T("Статус: ") .. STATUS_LABELS[status], status
            info.checked = settings.status == status
            info.func = function() statsDrilldown = nil; settings.status = status; Roster:Render() end
            UIDropDownMenu_AddButton(info, level)
        end
    end)
    frame.statusDropdown = statusDropdown

    local classDropdown = CreateFrame("Frame", "OldKrakenClassDropdown", frame, "UIDropDownMenuTemplate")
    OldKraken.UIStyle.Dropdown(classDropdown, {rounded = true})
    classDropdown:SetPoint("TOPLEFT", frame, "TOPLEFT", 395 - 16, -58)
    UIDropDownMenu_SetWidth(classDropdown, 124)
    UIDropDownMenu_JustifyText(classDropdown, "LEFT")
    UIDropDownMenu_Initialize(classDropdown, function(_, level)
        local info = UIDropDownMenu_CreateInfo()
        info.text = T("Клас: усі")
        info.value = "ALL"
        info.checked = settings.class == "ALL"
        info.func = function()
            statsDrilldown = nil
            settings.class = "ALL"
            Roster:Render()
        end
        UIDropDownMenu_AddButton(info, level)

        for _, classToken in ipairs(CLASS_ORDER) do
            local token = classToken
            local classInfo = UIDropDownMenu_CreateInfo()
            classInfo.text = ClassLabel(token)
            classInfo.value = token
            classInfo.checked = settings.class == token
            classInfo.func = function()
                statsDrilldown = nil
                settings.class = token
                Roster:Render()
            end
            UIDropDownMenu_AddButton(classInfo, level)
        end
    end)
    frame.classDropdown = classDropdown

    local filter = CreateFrame('Frame', 'OldKrakenRosterAddonFilter', frame, 'UIDropDownMenuTemplate')
    OldKraken.UIStyle.Dropdown(filter, {rounded = true})
    filter:SetPoint('TOPLEFT', frame, 'TOPLEFT', 559 - 16, -58)
    UIDropDownMenu_SetWidth(filter, 134)
    UIDropDownMenu_JustifyText(filter, 'LEFT')
    UIDropDownMenu_Initialize(filter, function(_, level)
        for _, entry in ipairs({{'all', T(ADDON_LABELS.all)}, {'yes', T(ADDON_LABELS.yes)}, {'unknown', T(ADDON_LABELS.unknown)}}) do
            local value, label = entry[1], entry[2]
            local info = UIDropDownMenu_CreateInfo()
            info.text = label; info.value = value; info.checked = addonFilter == value
            info.func = function() statsDrilldown = nil; addonFilter = value; UIDropDownMenu_SetText(filter, label); Roster:Render() end
            UIDropDownMenu_AddButton(info, level)
        end
        if IsAlphaVersionFilterEnabled() then
            for _, entry in ipairs(CollectAddonVersions()) do
                local value = 'ver:' .. entry.version
                local info = UIDropDownMenu_CreateInfo()
                info.text = string.format('%s (%d)', entry.version, entry.count)
                info.value = value
                info.checked = addonFilter == value
                info.func = function() statsDrilldown = nil; addonFilter = value; UIDropDownMenu_SetText(filter, AddonFilterLabel(value)); Roster:Render() end
                UIDropDownMenu_AddButton(info, level)
            end
        end
    end)
    UIDropDownMenu_SetText(filter, AddonFilterLabel(addonFilter)); frame.addonFilter = filter

    local filtersButton = CreateFrame("Button", "OldKrakenRosterFiltersButton", frame, "UIPanelButtonTemplate")
    OldKraken.UIStyle.Button(filtersButton, nil, {rounded = true})
    filtersButton:SetSize(72, 32)
    filtersButton:SetPoint("TOPLEFT", frame, "TOPLEFT", 733, -60)
    filtersButton:SetText(T("Фільтри"))
    frame.filtersButton = filtersButton

    local catcherParent = UIParent or frame
    local filtersCatcher = CreateFrame("Button", nil, catcherParent)
    filtersCatcher:SetAllPoints(catcherParent)
    if type(filtersCatcher.SetFrameStrata) == "function" then
        filtersCatcher:SetFrameStrata("DIALOG")
    end
    if type(filtersCatcher.SetFrameLevel) == "function" then
        filtersCatcher:SetFrameLevel(1)
    end
    if type(filtersCatcher.EnableMouse) == "function" then filtersCatcher:EnableMouse(true) end
    if type(filtersCatcher.RegisterForClicks) == "function" then
        filtersCatcher:RegisterForClicks("LeftButtonUp", "RightButtonUp")
    end
    filtersCatcher:Hide()
    frame.filtersCatcher = filtersCatcher

    local filtersPopover = CreateFrame("Frame", "OldKrakenRosterFiltersPopover", UIParent or frame)
    filtersPopover:SetSize(316, 190)
    filtersPopover:SetPoint("TOPRIGHT", filtersButton, "BOTTOMRIGHT", 0, -6)
    if type(filtersPopover.SetFrameStrata) == "function" then
        filtersPopover:SetFrameStrata("FULLSCREEN")
    end
    if type(filtersPopover.SetFrameLevel) == "function" then
        filtersPopover:SetFrameLevel(10)
    end
    if type(filtersPopover.EnableMouse) == "function" then filtersPopover:EnableMouse(true) end
    local popColors = OldKraken.UIStyle.Colors or {}
    local popBg = filtersPopover:CreateTexture(nil, "BACKGROUND", nil, -7)
    popBg:SetAllPoints(filtersPopover)
    local pCol = popColors.panel or {0.055, 0.07, 0.095, 0.98}
    popBg:SetColorTexture(pCol[1], pCol[2], pCol[3], 0.98)
    local pEdgeCol = popColors.buttonEdge or {0.20, 0.23, 0.29, 0.85}
    for _, side in ipairs({"TOP", "BOTTOM", "LEFT", "RIGHT"}) do
        local edge = filtersPopover:CreateTexture(nil, "BORDER", nil, -6)
        if type(edge.SetSnapToPixelGrid) == "function" then edge:SetSnapToPixelGrid(false) end
        if type(edge.SetTexelSnappingBias) == "function" then edge:SetTexelSnappingBias(0) end
        if side == "TOP" or side == "BOTTOM" then
            edge:SetPoint(side .. "LEFT", filtersPopover, side .. "LEFT", 0, 0)
            edge:SetPoint(side .. "RIGHT", filtersPopover, side .. "RIGHT", 0, 0)
            edge:SetHeight(1.5)
        else
            edge:SetPoint("TOP" .. side, filtersPopover, "TOP" .. side, 0, 0)
            edge:SetPoint("BOTTOM" .. side, filtersPopover, "BOTTOM" .. side, 0, 0)
            edge:SetWidth(1.5)
        end
        edge:SetColorTexture(pEdgeCol[1], pEdgeCol[2], pEdgeCol[3], pEdgeCol[4] or 1)
    end
    filtersPopover:Hide()
    frame.filtersPopover = filtersPopover

    local hubWasSpecial = false
    local function setPopoverSpecial(enable)
        if type(UISpecialFrames) ~= "table" then return end
        local function removeKey(key)
            for i = #UISpecialFrames, 1, -1 do
                if UISpecialFrames[i] == key then
                    table.remove(UISpecialFrames, i)
                    return true
                end
            end
            return false
        end
        if enable then
            hubWasSpecial = removeKey("OldKrakenHubFrame")
            removeKey("OldKrakenRosterFiltersPopover")
            table.insert(UISpecialFrames, "OldKrakenRosterFiltersPopover")
        else
            removeKey("OldKrakenRosterFiltersPopover")
            if hubWasSpecial then
                removeKey("OldKrakenHubFrame")
                table.insert(UISpecialFrames, "OldKrakenHubFrame")
                hubWasSpecial = false
            end
        end
    end

    filtersPopover:SetScript("OnShow", function()
        if type(frame.GetEffectiveScale) == "function" and type(UIParent) == "table" and type(UIParent.GetEffectiveScale) == "function" and type(filtersPopover.SetScale) == "function" then
            local uiScale = UIParent:GetEffectiveScale()
            local frameScale = frame:GetEffectiveScale()
            if type(uiScale) == "number" and uiScale > 0 and type(frameScale) == "number" and frameScale > 0 then
                filtersPopover:SetScale(frameScale / uiScale)
            end
        end
        filtersPopover:ClearAllPoints()
        filtersPopover:SetPoint("TOPRIGHT", filtersButton, "BOTTOMRIGHT", 0, -6)
        if type(filtersCatcher.SetFrameStrata) == "function" then filtersCatcher:SetFrameStrata("DIALOG") end
        if type(filtersCatcher.SetFrameLevel) == "function" then filtersCatcher:SetFrameLevel(1) end
        if type(filtersPopover.SetFrameStrata) == "function" then filtersPopover:SetFrameStrata("FULLSCREEN") end
        if type(filtersPopover.SetFrameLevel) == "function" then filtersPopover:SetFrameLevel(10) end
        filtersCatcher:Show()
        setPopoverSpecial(true)
    end)
    filtersPopover:SetScript("OnHide", function()
        filtersCatcher:Hide()
        setPopoverSpecial(false)
        if type(CloseDropDownMenus) == "function" then CloseDropDownMenus() end
    end)
    filtersCatcher:SetScript("OnClick", function()
        filtersPopover:Hide()
    end)

    filtersButton:SetScript("OnClick", function()
        if filtersPopover:IsShown() then
            filtersPopover:Hide()
        else
            filtersPopover:Show()
        end
    end)
    if type(frame.HookScript) == "function" then
        frame:HookScript("OnHide", function() filtersPopover:Hide() end)
    end

    local mutedLvl = popColors.mutedText or {0.63, 0.67, 0.73}
    local rankLabel = filtersPopover:CreateFontString(nil, "OVERLAY", "GameFontHighlightSmall")
    rankLabel:SetPoint("TOPLEFT", filtersPopover, "TOPLEFT", 14, -20)
    if OldKraken.UIStyle.Font then OldKraken.UIStyle.Font(rankLabel, 12, false) end
    rankLabel:SetTextColor(mutedLvl[1], mutedLvl[2], mutedLvl[3])
    rankLabel:SetText(T("Ранг:"))

    local rankDropdown = CreateFrame("Frame", "OldKrakenRosterRankDropdown", filtersPopover, "UIDropDownMenuTemplate")
    OldKraken.UIStyle.Dropdown(rankDropdown, {rounded = true})
    rankDropdown:SetPoint("TOPLEFT", filtersPopover, "TOPLEFT", 108 - 16, -10)
    UIDropDownMenu_SetWidth(rankDropdown, 174)
    UIDropDownMenu_JustifyText(rankDropdown, "LEFT")
    UIDropDownMenu_Initialize(rankDropdown, function(_, level)
        local allInfo = UIDropDownMenu_CreateInfo()
        allInfo.text = T("Ранг: усі")
        allInfo.value = "all"
        allInfo.checked = rankFilter == "all"
        allInfo.func = function()
            statsDrilldown = nil
            rankFilter = "all"
            Roster:Render()
        end
        UIDropDownMenu_AddButton(allInfo, level)

        for _, r in ipairs(CollectGuildRanks()) do
            local rk = r
            local info = UIDropDownMenu_CreateInfo()
            info.text = rk.name
            info.value = rk.key
            info.checked = rankFilter == rk.key
            info.func = function()
                statsDrilldown = nil
                rankFilter = rk.key
                Roster:Render()
            end
            UIDropDownMenu_AddButton(info, level)
        end
    end)
    UIDropDownMenu_SetText(rankDropdown, RankFilterLabel(rankFilter))
    frame.rankDropdown = rankDropdown

    local levelLabel = filtersPopover:CreateFontString(nil, "OVERLAY", "GameFontHighlightSmall")
    levelLabel:SetPoint("TOPLEFT", filtersPopover, "TOPLEFT", 14, -64)
    if OldKraken.UIStyle.Font then OldKraken.UIStyle.Font(levelLabel, 12, false) end
    levelLabel:SetTextColor(mutedLvl[1], mutedLvl[2], mutedLvl[3])
    levelLabel:SetText(T("Рівень:"))

    local function parseLevelBound(box)
        local txt = box and box:GetText() or ""
        local n = tonumber(txt)
        if not n or n < 1 then return nil end
        if n > 60 then n = 60 end
        return math.floor(n)
    end

    local minLevelBox = CreateFrame("EditBox", "OldKrakenRosterMinLevel", filtersPopover, "InputBoxTemplate")
    OldKraken.UIStyle.Input(minLevelBox, {rounded = true})
    minLevelBox:SetSize(46, 28)
    minLevelBox:SetPoint("TOPLEFT", filtersPopover, "TOPLEFT", 108, -56)
    minLevelBox:SetAutoFocus(false)
    if minLevelBox.SetNumeric then minLevelBox:SetNumeric(true) end
    if minLevelBox.SetMaxLetters then minLevelBox:SetMaxLetters(2) end
    if minLevelBox.SetJustifyH then minLevelBox:SetJustifyH("CENTER") end
    local minHint = minLevelBox:CreateFontString(nil, "OVERLAY", "GameFontHighlightSmall")
    minHint:SetPoint("CENTER", minLevelBox, "CENTER", 0, 0)
    if OldKraken.UIStyle.Font then OldKraken.UIStyle.Font(minHint, 11, false) end
    minHint:SetTextColor(mutedLvl[1], mutedLvl[2], mutedLvl[3])
    minHint:SetText(T("від"))
    local function syncLevelHints()
        local minFocused = type(minLevelBox.HasFocus) == "function" and minLevelBox:HasFocus()
        minHint:SetShown(not minFocused and (minLevelBox:GetText() or "") == "")
        if frame.maxHint and frame.maxLevelBox then
            local maxFocused = type(frame.maxLevelBox.HasFocus) == "function" and frame.maxLevelBox:HasFocus()
            frame.maxHint:SetShown(not maxFocused and (frame.maxLevelBox:GetText() or "") == "")
        end
    end
    minLevelBox:SetScript("OnEditFocusGained", function() minHint:Hide() end)
    minLevelBox:SetScript("OnEditFocusLost", function() syncLevelHints() end)
    minLevelBox:SetScript("OnTextChanged", function(self)
        if not drawing then statsDrilldown = nil end
        minLevelFilter = parseLevelBound(self)
        syncLevelHints()
        if not drawing then Roster:Render() end
    end)
    minLevelBox:SetScript("OnEnterPressed", function(self) self:ClearFocus() end)
    minLevelBox:SetScript("OnEscapePressed", function(self)
        self:ClearFocus()
        filtersPopover:Hide()
    end)
    frame.minLevelBox = minLevelBox

    local levelDash = filtersPopover:CreateFontString(nil, "OVERLAY", "GameFontHighlightSmall")
    levelDash:SetPoint("LEFT", minLevelBox, "RIGHT", 6, 0)
    if mutedLvl then levelDash:SetTextColor(mutedLvl[1], mutedLvl[2], mutedLvl[3]) end
    levelDash:SetText("–")

    local maxLevelBox = CreateFrame("EditBox", "OldKrakenRosterMaxLevel", filtersPopover, "InputBoxTemplate")
    OldKraken.UIStyle.Input(maxLevelBox, {rounded = true})
    maxLevelBox:SetSize(46, 28)
    maxLevelBox:SetPoint("LEFT", levelDash, "RIGHT", 6, 0)
    maxLevelBox:SetAutoFocus(false)
    if maxLevelBox.SetNumeric then maxLevelBox:SetNumeric(true) end
    if maxLevelBox.SetMaxLetters then maxLevelBox:SetMaxLetters(2) end
    if maxLevelBox.SetJustifyH then maxLevelBox:SetJustifyH("CENTER") end
    local maxHint = maxLevelBox:CreateFontString(nil, "OVERLAY", "GameFontHighlightSmall")
    maxHint:SetPoint("CENTER", maxLevelBox, "CENTER", 0, 0)
    if OldKraken.UIStyle.Font then OldKraken.UIStyle.Font(maxHint, 11, false) end
    maxHint:SetTextColor(mutedLvl[1], mutedLvl[2], mutedLvl[3])
    maxHint:SetText(T("до"))
    frame.maxHint = maxHint
    maxLevelBox:SetScript("OnEditFocusGained", function() maxHint:Hide() end)
    maxLevelBox:SetScript("OnEditFocusLost", function() syncLevelHints() end)
    maxLevelBox:SetScript("OnTextChanged", function(self)
        if not drawing then statsDrilldown = nil end
        maxLevelFilter = parseLevelBound(self)
        syncLevelHints()
        if not drawing then Roster:Render() end
    end)
    minLevelBox:SetScript("OnTabPressed", function(self)
        self:ClearFocus()
        if maxLevelBox.SetFocus then maxLevelBox:SetFocus() end
    end)
    maxLevelBox:SetScript("OnTabPressed", function(self)
        self:ClearFocus()
        if minLevelBox.SetFocus then minLevelBox:SetFocus() end
    end)
    maxLevelBox:SetScript("OnEnterPressed", function(self) self:ClearFocus() end)
    maxLevelBox:SetScript("OnEscapePressed", function(self)
        self:ClearFocus()
        filtersPopover:Hide()
    end)
    frame.maxLevelBox = maxLevelBox

    local inactivityLabel = filtersPopover:CreateFontString(nil, "OVERLAY", "GameFontHighlightSmall")
    inactivityLabel:SetPoint("TOPLEFT", filtersPopover, "TOPLEFT", 14, -108)
    if OldKraken.UIStyle.Font then OldKraken.UIStyle.Font(inactivityLabel, 12, false) end
    inactivityLabel:SetTextColor(mutedLvl[1], mutedLvl[2], mutedLvl[3])
    inactivityLabel:SetText(T("Останній вхід:"))

    local inactivityDropdown = CreateFrame("Frame", "OldKrakenRosterInactivityDropdown", filtersPopover, "UIDropDownMenuTemplate")
    OldKraken.UIStyle.Dropdown(inactivityDropdown, {rounded = true})
    inactivityDropdown:SetPoint("TOPLEFT", filtersPopover, "TOPLEFT", 108 - 16, -98)
    UIDropDownMenu_SetWidth(inactivityDropdown, 174)
    UIDropDownMenu_JustifyText(inactivityDropdown, "LEFT")
    UIDropDownMenu_Initialize(inactivityDropdown, function(_, level)
        for _, entry in ipairs(INACTIVITY_OPTIONS) do
            local value, label = entry[1], T(entry[2])
            local info = UIDropDownMenu_CreateInfo()
            info.text = label
            info.value = value
            info.checked = inactivityFilter == value
            info.func = function()
                statsDrilldown = nil
                inactivityFilter = value
                Roster:Render()
            end
            UIDropDownMenu_AddButton(info, level)
        end
    end)
    UIDropDownMenu_SetText(inactivityDropdown, InactivityFilterLabel(inactivityFilter))
    frame.inactivityDropdown = inactivityDropdown

    local sortLabel = filtersPopover:CreateFontString(nil, "OVERLAY", "GameFontHighlightSmall")
    sortLabel:SetPoint("TOPLEFT", filtersPopover, "TOPLEFT", 14, -152)
    if OldKraken.UIStyle.Font then OldKraken.UIStyle.Font(sortLabel, 12, false) end
    sortLabel:SetTextColor(mutedLvl[1], mutedLvl[2], mutedLvl[3])
    sortLabel:SetText(T("Сортування:"))

    local sortDropdown = CreateFrame("Frame", "OldKrakenRosterSortDropdown", filtersPopover, "UIDropDownMenuTemplate")
    OldKraken.UIStyle.Dropdown(sortDropdown, {rounded = true})
    sortDropdown:SetPoint("TOPLEFT", filtersPopover, "TOPLEFT", 108 - 16, -142)
    UIDropDownMenu_SetWidth(sortDropdown, 174)
    UIDropDownMenu_JustifyText(sortDropdown, "LEFT")
    UIDropDownMenu_Initialize(sortDropdown, function(_, level)
        local sortModes = {
            { "column", T("За колонкою"), function()
                statsDrilldown = nil
                if settings.sort == "lastOnline" then
                    settings.sort = "level"
                    settings.ascending = true
                end
                Roster:Render()
            end, settings.sort ~= "lastOnline" },
            { "lastOnlineDesc", T("Останній вхід (найдавніші)"), function()
                statsDrilldown = nil
                settings.sort = "lastOnline"
                settings.ascending = false
                Roster:Render()
            end, settings.sort == "lastOnline" and not settings.ascending },
            { "lastOnlineAsc", T("Останній вхід (найновіші)"), function()
                statsDrilldown = nil
                settings.sort = "lastOnline"
                settings.ascending = true
                Roster:Render()
            end, settings.sort == "lastOnline" and settings.ascending },
        }
        for _, mode in ipairs(sortModes) do
            local info = UIDropDownMenu_CreateInfo()
            info.text = mode[2]
            info.value = mode[1]
            info.checked = mode[4]
            info.func = mode[3]
            UIDropDownMenu_AddButton(info, level)
        end
    end)
    UIDropDownMenu_SetText(sortDropdown, SortModeLabel())
    frame.sortDropdown = sortDropdown

    local exportDialog
    local function ShowExportDialog(tsvText)
        if not exportDialog then
            local d = CreateFrame("Frame", "OldKrakenRosterExportFrame", UIParent)
            d:SetSize(640, 400)
            d:SetPoint("CENTER")
            if d.SetMovable then d:SetMovable(true) end
            if d.EnableMouse then d:EnableMouse(true) end
            if d.RegisterForDrag then d:RegisterForDrag("LeftButton") end
            if d.SetScript and d.StartMoving then
                d:SetScript("OnDragStart", d.StartMoving)
                d:SetScript("OnDragStop", d.StopMovingOrSizing)
            end
            OldKraken.UIStyle.Window(d)
            if type(d.SetFrameStrata) == "function" then d:SetFrameStrata("FULLSCREEN_DIALOG") end
            if type(UISpecialFrames) == "table" then table.insert(UISpecialFrames, "OldKrakenRosterExportFrame") end

            local title = d:CreateFontString(nil, "OVERLAY", "GameFontNormal")
            title:SetPoint("TOPLEFT", d, "TOPLEFT", 16, -9)
            if OldKraken.UIStyle.Font then OldKraken.UIStyle.Font(title, 14, true) end
            local g = OldKraken.UIStyle.Colors and OldKraken.UIStyle.Colors.brandGold
            if g then title:SetTextColor(g[1], g[2], g[3]) end
            title:SetText(T("Експорт ростера (TSV для Excel / Google Sheets)"))

            local close = CreateFrame("Button", nil, d, "UIPanelButtonTemplate")
            close:SetSize(22, 22)
            close:SetPoint("TOPRIGHT", d, "TOPRIGHT", -8, -5)
            close:SetText("×")
            OldKraken.UIStyle.Button(close, nil, {rounded = true})
            close:SetScript("OnClick", function() d:Hide() end)

            local scroll = CreateFrame("ScrollFrame", "OldKrakenRosterExportScroll", d, "UIPanelScrollFrameTemplate")
            scroll:SetPoint("TOPLEFT", d, "TOPLEFT", 16, -44)
            scroll:SetPoint("BOTTOMRIGHT", d, "BOTTOMRIGHT", -34, 40)
            if OldKraken.UIStyle.ScrollBar then OldKraken.UIStyle.ScrollBar(scroll) end

            local edit = CreateFrame("EditBox", nil, scroll)
            edit:SetMultiLine(true)
            edit:SetAutoFocus(false)
            if OldKraken.UIStyle.Font then OldKraken.UIStyle.Font(edit, 12, false) end
            edit:SetWidth(570)
            edit:SetTextColor(0.92, 0.94, 0.97)
            edit:SetScript("OnEscapePressed", function() d:Hide() end)
            scroll:SetScrollChild(edit)

            local hint = d:CreateFontString(nil, "OVERLAY", "GameFontHighlightSmall")
            hint:SetPoint("BOTTOMLEFT", d, "BOTTOMLEFT", 16, 14)
            if mutedLvl then hint:SetTextColor(mutedLvl[1], mutedLvl[2], mutedLvl[3]) end
            hint:SetText(T("Натисніть Ctrl+C для копіювання, потім Ctrl+V у таблиці"))

            d.edit = edit
            d.scroll = scroll
            exportDialog = d
        end
        local text = tsvText or ""
        if exportDialog.edit.SetHeight then
            local _, nl = string.gsub(text, "\n", "")
            exportDialog.edit:SetHeight(math.max(300, (nl + 2) * 15 + 24))
        end
        exportDialog.edit:SetText(text)
        if exportDialog.scroll and exportDialog.scroll.UpdateScrollChildRect then
            exportDialog.scroll:UpdateScrollChildRect()
        end
        exportDialog:Show()
        if exportDialog.Raise then exportDialog:Raise() end
        if exportDialog.edit.SetFocus then exportDialog.edit:SetFocus() end
        if exportDialog.edit.HighlightText then exportDialog.edit:HighlightText() end
    end

    local exportButton = CreateFrame("Button", "OldKrakenRosterExportButton", frame, "UIPanelButtonTemplate")
    OldKraken.UIStyle.Button(exportButton, nil, {rounded = true})
    exportButton:SetSize(112, 26)
    exportButton:SetPoint("TOPLEFT", frame, "TOPLEFT", 775, -575)
    exportButton:SetText(T("Експорт TSV"))
    exportButton:SetScript("OnClick", function()
        ShowExportDialog(Roster:BuildExportTSV())
    end)
    frame.exportButton = exportButton

    local backToStatsButton = CreateFrame("Button", "OldKrakenRosterBackToStatsButton", frame, "UIPanelButtonTemplate")
    OldKraken.UIStyle.Button(backToStatsButton, nil, {rounded = true})
    backToStatsButton:SetSize(136, 26)
    backToStatsButton:SetPoint("RIGHT", exportButton, "LEFT", -8, 0)
    backToStatsButton:SetText(T("← До Статистики"))
    backToStatsButton:SetScript("OnClick", function()
        if frame.showStatsTab then frame.showStatsTab() end
    end)
    backToStatsButton:Hide()
    frame.backToStatsButton = backToStatsButton

    local resetButton = CreateFrame("Button", "OldKrakenRosterResetButton", frame, "UIPanelButtonTemplate")
    OldKraken.UIStyle.Button(resetButton, nil, {rounded = true})
    resetButton:SetSize(74, 32)
    resetButton:SetPoint("TOPLEFT", frame, "TOPLEFT", 813, -60)
    resetButton:SetText(T("Скинути"))
    local muted = OldKraken.UIStyle.Colors and OldKraken.UIStyle.Colors.mutedText or {0.63, 0.67, 0.73}
    local resetLabel = resetButton:GetFontString()
    if resetLabel and muted then resetLabel:SetTextColor(muted[1], muted[2], muted[3]) end
    resetButton:SetScript("OnClick", function()
        statsDrilldown = nil
        settings.search = ""
        settings.status = "all"
        settings.class = "ALL"
        if settings.sort == "lastOnline" then
            settings.sort = "level"
            settings.ascending = true
        end
        addonFilter = "all"
        rankFilter = "all"
        inactivityFilter = "all"
        minLevelFilter = nil
        maxLevelFilter = nil
        searchBox:SetText("")
        minLevelBox:SetText("")
        maxLevelBox:SetText("")
        if frame.searchHint then frame.searchHint:Show() end
        Roster:Render()
    end)
    frame.resetButton = resetButton

    local summary = frame:CreateFontString(nil, "OVERLAY", "GameFontHighlightSmall")
    summary:SetPoint("TOPLEFT", frame, "TOPLEFT", 14, -582)
    summary:SetPoint("RIGHT", exportButton, "LEFT", -8, 0)
    summary:SetJustifyH("LEFT")
    if summary.SetWordWrap then summary:SetWordWrap(false) end
    if OldKraken.UIStyle.Colors and OldKraken.UIStyle.Colors.mutedText then
        local m = OldKraken.UIStyle.Colors.mutedText
        summary:SetTextColor(m[1], m[2], m[3])
    end
    frame.summaryText = summary
    frame.footerText = summary

    CreateColumnHeader(frame, T("ІМ'Я"), "name", 40, 175)
    CreateColumnHeader(frame, T("РАНГ"), "rank", 225, 105)
    CreateColumnHeader(frame, T("РІВ."), "level", 340, 44)
    CreateColumnHeader(frame, T("КЛАС"), "class", 394, 80)
    CreateColumnHeader(frame, T("ЛОКАЦІЯ"), "zone", 484, 168)
    CreateColumnHeader(frame, T("ПРОФЕСІЇ"), nil, 662, 96)
    frame.addonHeader = CreateColumnHeader(frame, T("АДДОН"), nil, 766, 118)

    local headerDivider = frame:CreateTexture(nil, "ARTWORK")
    headerDivider:SetPoint("TOPLEFT", frame, "TOPLEFT", 1, -155)
    headerDivider:SetSize(898, 1)
    local divColor = OldKraken.UIStyle.Colors and OldKraken.UIStyle.Colors.divider or {0.20, 0.23, 0.29, 0.85}
    headerDivider:SetColorTexture(unpack(divColor))

    local footerDivider = frame:CreateTexture(nil, "ARTWORK")
    footerDivider:SetPoint("TOPLEFT", frame, "TOPLEFT", 1, -568)
    footerDivider:SetSize(898, 1)
    footerDivider:SetColorTexture(unpack(divColor))

    local scroll = CreateFrame("ScrollFrame", "OldKrakenRosterScrollFrame", frame, "UIPanelScrollFrameTemplate")
    scroll:SetPoint("TOPLEFT", frame, "TOPLEFT", 1, -155)
    scroll:SetPoint("BOTTOMRIGHT", frame, "BOTTOMRIGHT", -6, 46)
    scroll:EnableMouseWheel(true)
    if scroll.SetClipsChildren then pcall(scroll.SetClipsChildren, scroll, true) end
    if OldKraken.UIStyle.ScrollBar then OldKraken.UIStyle.ScrollBar(scroll, {inside = true, autoHide = false}) end

    local emptyText = frame:CreateFontString(nil, "OVERLAY", "GameFontHighlight")
    emptyText:SetPoint("CENTER", scroll, "CENTER", 0, 14)
    emptyText:SetText(T("За обраними фільтрами гравців не знайдено."))
    if OldKraken.UIStyle.Font then OldKraken.UIStyle.Font(emptyText, 13) end
    if OldKraken.UIStyle.Colors and OldKraken.UIStyle.Colors.mutedText then
        local m = OldKraken.UIStyle.Colors.mutedText
        emptyText:SetTextColor(m[1], m[2], m[3])
    end
    emptyText:Hide()
    frame.emptyText = emptyText

    local emptyReset = CreateFrame("Button", nil, frame, "UIPanelButtonTemplate")
    OldKraken.UIStyle.Button(emptyReset, nil, {rounded = true})
    emptyReset:SetSize(140, 32)
    emptyReset:SetPoint("TOP", emptyText, "BOTTOM", 0, -12)
    emptyReset:SetText(T("Скинути фільтри"))
    emptyReset:SetScript("OnClick", function()
        if resetButton and resetButton.GetScript then
            local onClick = resetButton:GetScript("OnClick")
            if onClick then onClick() end
        end
    end)
    emptyReset:Hide()
    frame.emptyReset = emptyReset

    local content = CreateFrame("Frame", nil, scroll)
    content:SetSize(CONTENT_WIDTH, 1)
    scroll:SetScrollChild(content)

    scroll:SetScript("OnMouseWheel", function(self, delta)
        if OldKraken.UIHub and OldKraken.UIHub.HandleScaleWheel and OldKraken.UIHub:HandleScaleWheel(delta) then return end
        local current = self:GetVerticalScroll()
        local maximum = math.max(0, content:GetHeight() - self:GetHeight())
        local nextValue = math.max(0, math.min(maximum, current - delta * ROW_HEIGHT * 3))
        self:SetVerticalScroll(nextValue)
    end)

    local previousScroll = scroll:GetScript('OnVerticalScroll')
    scroll:SetScript('OnVerticalScroll', function(self, offset)
        if previousScroll then previousScroll(self, offset) end
        if not drawing then Roster:RenderVisible(true) end
    end)
    local previousResize = scroll:GetScript('OnSizeChanged')
    scroll:SetScript('OnSizeChanged', function(self, width, height)
        if previousResize then previousResize(self, width, height) end
        if not drawing then Roster:RenderVisible() end
    end)
    local function createProfilePanel(parent)
        local colors = OldKraken.UIStyle.Colors or {}
        local panel = CreateFrame('Frame', nil, parent)
        panel:SetPoint('TOPLEFT', parent, 'TOPLEFT', 0, -48)
        panel:SetPoint('BOTTOMRIGHT', parent, 'BOTTOMRIGHT', 0, 0)
        panel:SetFrameLevel((type(parent.GetFrameLevel) == 'function' and parent:GetFrameLevel() or 1) + 12)
        panel:EnableMouse(true)
        local bg = panel:CreateTexture(nil, 'BACKGROUND')
        bg:SetAllPoints(panel)
        local winCol = colors.window or {0.025, 0.035, 0.055, 1}
        bg:SetColorTexture(winCol[1], winCol[2], winCol[3], 1)

        local backBtn = CreateFrame('Button', nil, panel, 'UIPanelButtonTemplate')
        OldKraken.UIStyle.Button(backBtn, nil, {rounded = true})
        backBtn:SetSize(172, 30)
        backBtn:SetPoint('TOPLEFT', panel, 'TOPLEFT', 14, -10)
        backBtn:SetText(T('‹ Назад до ростера'))
        backBtn:SetScript('OnClick', function() if CloseMemberProfile then CloseMemberProfile() end end)
        panel.backButton = backBtn

        if OldKraken.UIStyle.Panel then
            OldKraken.UIStyle.Panel(panel, 14, -50, 872, 108)
            OldKraken.UIStyle.Panel(panel, 14, -172, 426, 138)
            OldKraken.UIStyle.Panel(panel, 460, -172, 426, 138)
            OldKraken.UIStyle.Panel(panel, 14, -324, 872, 74)
        end

        local nameText = panel:CreateFontString(nil, 'OVERLAY', 'GameFontNormalLarge')
        nameText:SetPoint('TOPLEFT', panel, 'TOPLEFT', 32, -66)
        if OldKraken.UIStyle.Font then OldKraken.UIStyle.Font(nameText, 19, true) end
        panel.nameText = nameText

        local metaText = panel:CreateFontString(nil, 'OVERLAY', 'GameFontHighlight')
        metaText:SetPoint('TOPLEFT', panel, 'TOPLEFT', 32, -96)
        if OldKraken.UIStyle.Font then OldKraken.UIStyle.Font(metaText, 13) end
        panel.metaText = metaText

        local statusDot = panel:CreateTexture(nil, 'OVERLAY')
        statusDot:SetSize(10, 10)
        statusDot:SetPoint('TOPLEFT', panel, 'TOPLEFT', 32, -126)
        panel.statusDot = statusDot

        local statusText = panel:CreateFontString(nil, 'OVERLAY', 'GameFontHighlight')
        statusText:SetPoint('LEFT', statusDot, 'RIGHT', 8, 0)
        if OldKraken.UIStyle.Font then OldKraken.UIStyle.Font(statusText, 13) end
        panel.statusText = statusText

        local addonText = panel:CreateFontString(nil, 'OVERLAY', 'GameFontHighlightSmall')
        addonText:SetPoint('TOPRIGHT', panel, 'TOPRIGHT', -32, -72)
        addonText:SetJustifyH('RIGHT')
        if OldKraken.UIStyle.Font then OldKraken.UIStyle.Font(addonText, 12) end
        panel.addonText = addonText

        local altSummaryText = panel:CreateFontString(nil, 'OVERLAY', 'GameFontHighlightSmall')
        altSummaryText:SetPoint('TOPRIGHT', panel, 'TOPRIGHT', -32, -96)
        altSummaryText:SetJustifyH('RIGHT')
        if OldKraken.UIStyle.Font then OldKraken.UIStyle.Font(altSummaryText, 12) end
        panel.altSummaryText = altSummaryText

        local specTitle = panel:CreateFontString(nil, 'OVERLAY', 'GameFontNormal')
        specTitle:SetPoint('TOPLEFT', panel, 'TOPLEFT', 32, -188)
        specTitle:SetText(T('Спеціалізація'))
        if OldKraken.UIStyle.Font then OldKraken.UIStyle.Font(specTitle, 14, true) end
        if colors.brandGold then specTitle:SetTextColor(colors.brandGold[1], colors.brandGold[2], colors.brandGold[3]) end

        local specIcon = panel:CreateTexture(nil, 'OVERLAY')
        specIcon:SetSize(36, 36)
        specIcon:SetPoint('TOPLEFT', panel, 'TOPLEFT', 32, -222)
        panel.specIcon = specIcon

        local specName = panel:CreateFontString(nil, 'OVERLAY', 'GameFontHighlight')
        specName:SetPoint('TOPLEFT', panel, 'TOPLEFT', 78, -222)
        specName:SetWidth(344)
        specName:SetJustifyH('LEFT')
        if OldKraken.UIStyle.Font then OldKraken.UIStyle.Font(specName, 14, true) end
        panel.specName = specName

        local specPoints = panel:CreateFontString(nil, 'OVERLAY', 'GameFontHighlightSmall')
        specPoints:SetPoint('TOPLEFT', panel, 'TOPLEFT', 78, -244)
        if OldKraken.UIStyle.Font then OldKraken.UIStyle.Font(specPoints, 13) end
        if colors.mutedText then specPoints:SetTextColor(colors.mutedText[1], colors.mutedText[2], colors.mutedText[3]) end
        panel.specPoints = specPoints

        local profTitle = panel:CreateFontString(nil, 'OVERLAY', 'GameFontNormal')
        profTitle:SetPoint('TOPLEFT', panel, 'TOPLEFT', 478, -188)
        profTitle:SetText(T('Професії'))
        if OldKraken.UIStyle.Font then OldKraken.UIStyle.Font(profTitle, 14, true) end
        if colors.brandGold then profTitle:SetTextColor(colors.brandGold[1], colors.brandGold[2], colors.brandGold[3]) end

        local profEmpty = panel:CreateFontString(nil, 'OVERLAY', 'GameFontHighlightSmall')
        profEmpty:SetPoint('TOPLEFT', panel, 'TOPLEFT', 478, -222)
        profEmpty:SetWidth(390)
        profEmpty:SetJustifyH('LEFT')
        if OldKraken.UIStyle.Font then OldKraken.UIStyle.Font(profEmpty, 13) end
        if colors.mutedText then profEmpty:SetTextColor(colors.mutedText[1], colors.mutedText[2], colors.mutedText[3]) end
        panel.profEmpty = profEmpty

        panel.profRows = {}
        local rowHoverCol = colors.actionBlue or {0.24, 0.38, 0.75, 0.24}
        for i = 1, 2 do
            local prow = CreateFrame('Button', nil, panel)
            prow:SetSize(390, 32)
            prow:SetPoint('TOPLEFT', panel, 'TOPLEFT', 478, -218 - (i - 1) * 38)
            local phighlight = prow:CreateTexture(nil, 'HIGHLIGHT')
            phighlight:SetAllPoints(prow)
            phighlight:SetColorTexture(rowHoverCol[1], rowHoverCol[2], rowHoverCol[3], 0.16)
            prow:SetHighlightTexture(phighlight)
            prow.icon = prow:CreateTexture(nil, 'ARTWORK')
            prow.icon:SetSize(24, 24)
            prow.icon:SetPoint('LEFT', prow, 'LEFT', 2, 0)
            prow.text = prow:CreateFontString(nil, 'OVERLAY', 'GameFontHighlight')
            prow.text:SetPoint('LEFT', prow.icon, 'RIGHT', 10, 0)
            prow.text:SetWidth(190)
            prow.text:SetJustifyH('LEFT')
            if OldKraken.UIStyle.Font then OldKraken.UIStyle.Font(prow.text, 13) end
            prow.value = prow:CreateFontString(nil, 'OVERLAY', 'GameFontHighlightSmall')
            prow.value:SetPoint('RIGHT', prow, 'RIGHT', -4, 0)
            prow.value:SetWidth(160)
            prow.value:SetJustifyH('RIGHT')
            if OldKraken.UIStyle.Font then OldKraken.UIStyle.Font(prow.value, 13) end
            if colors.mutedText then prow.value:SetTextColor(colors.mutedText[1], colors.mutedText[2], colors.mutedText[3]) end
            prow:SetScript('OnClick', function(self)
                if self.memberName and self.professionID and OldKraken.WorkshopRecipes then
                    local targetMember = panel.member
                    OldKraken.WorkshopRecipes:ShowMemberProfession(self.memberName, self.professionID, function()
                        Roster:Show()
                        if targetMember and OpenMemberProfile then OpenMemberProfile(targetMember) end
                    end)
                end
            end)
            prow:Hide()
            panel.profRows[i] = prow
        end

        local function makeActionBtn(label, x, width, variant, onClick)
            local b = CreateFrame('Button', nil, panel, 'UIPanelButtonTemplate')
            OldKraken.UIStyle.Button(b, variant, {rounded = true})
            b:SetSize(width, 34)
            b:SetPoint('TOPLEFT', panel, 'TOPLEFT', x, -344)
            b:SetText(label)
            b:SetScript('OnClick', onClick)
            return b
        end
        panel.whisperButton = makeActionBtn(T('Шепнути'), 32, 130, nil, function()
            if panel.member and panel.member.isOnline and not isSelfMember(panel.member.name) and type(ChatFrame_SendTell) == 'function' then
                ChatFrame_SendTell(panel.member.name)
            end
        end)
        panel.inviteButton = makeActionBtn(T('Запросити в групу'), 172, 168, nil, function()
            if panel.member and panel.member.isOnline and not isSelfMember(panel.member.name) and OldKraken.InvitePlayer then
                OldKraken:InvitePlayer(panel.member.name)
            end
        end)
        panel.recipesButton = makeActionBtn(T('Переглянути рецепти'), 350, 180, 'primary', function()
            if panel.member and panel.firstCraftProfessionID and OldKraken.WorkshopRecipes then
                local targetMember = panel.member
                OldKraken.WorkshopRecipes:ShowMemberProfession(panel.member.name, panel.firstCraftProfessionID, function()
                    Roster:Show()
                    if targetMember and OpenMemberProfile then OpenMemberProfile(targetMember) end
                end)
            end
        end)
        panel.orderButton = makeActionBtn(T('Створити замовлення'), 540, 180, nil, function()
            if OldKraken.WorkshopOrders then
                local targetMember = panel.member
                local preferredProf = panel.firstCraftProfessionID
                OldKraken.WorkshopOrders:Show()
                if type(OldKraken.WorkshopOrders.OpenCreateForm) == 'function' then
                    OldKraken.WorkshopOrders:OpenCreateForm(preferredProf, function()
                        Roster:Show()
                        if targetMember and OpenMemberProfile then OpenMemberProfile(targetMember) end
                    end)
                end
            end
        end)
        panel.copyButton = makeActionBtn(T("Скопіювати ім'я"), 730, 140, nil, function()
            if panel.member then CopyName(panel.member.name) end
        end)
        panel.makeMainButton = makeActionBtn(T('Зробити мейном'), 412, 160, nil, function()
            if panel.member and OldKraken.GuildRosterAlts and type(OldKraken.GuildRosterAlts.SetMain) == 'function' then
                OldKraken.GuildRosterAlts:SetMain(panel.member.name)
            end
        end)
        panel.makeMainButton:Hide()
        panel.kickButton = makeActionBtn(T('Вигнати з гільдії'), 32, 180, 'danger', function()
            if panel.member and CanKickMember(panel.member) then
                OpenKickDialog(panel.member)
            end
        end)
        panel.kickButton:SetSize(180, 26)
        panel.kickButton:ClearAllPoints()
        panel.kickButton:SetPoint('TOPRIGHT', panel, 'TOPRIGHT', -32, -118)
        do
            local btn = panel.kickButton
            local dangerFill = colors.dangerButton or {0.38, 0.12, 0.13, 1}
            local dangerEdge = colors.dangerButtonEdge or {0.82, 0.32, 0.30, 1}
            local dangerText = colors.danger or {1, 0.48, 0.43}
            local textColor = colors.text or {0.93, 0.94, 0.96}
            local function applyGhostDanger(hovered)
                if type(btn.fillParts) == 'table' then
                    local r, g, b, a = hovered and dangerFill[1] or 0.14, hovered and dangerFill[2] or 0.06, hovered and dangerFill[3] or 0.07, hovered and (dangerFill[4] or 1) or 0.72
                    for _, t in ipairs(btn.fillParts) do if t and t.SetVertexColor then t:SetVertexColor(r, g, b, a) end end
                end
                if type(btn.ringParts) == 'table' then
                    local r, g, b, a = hovered and dangerEdge[1] or 0.68, hovered and dangerEdge[2] or 0.26, hovered and dangerEdge[3] or 0.26, hovered and (dangerEdge[4] or 1) or 0.85
                    for _, t in ipairs(btn.ringParts) do if t and t.SetVertexColor then t:SetVertexColor(r, g, b, a) end end
                end
                local fs = type(btn.GetFontString) == 'function' and btn:GetFontString()
                if fs and fs.SetTextColor then
                    local tc = hovered and textColor or dangerText
                    fs:SetTextColor(tc[1], tc[2], tc[3])
                end
            end
            local hl = type(btn.GetHighlightTexture) == 'function' and btn:GetHighlightTexture()
            if hl and hl.SetVertexColor then hl:SetVertexColor(0.82, 0.24, 0.22, 0.22) end
            applyGhostDanger(false)
            btn:SetScript('OnEnter', function() applyGhostDanger(true) end)
            btn:SetScript('OnLeave', function() applyGhostDanger(false) end)
        end
        panel.rankButton = CreateFrame('Button', nil, panel, 'UIPanelButtonTemplate')
        OldKraken.UIStyle.Button(panel.rankButton, 'primary', {rounded = true})
        panel.rankButton:SetSize(180, 26)
        panel.rankButton:SetPoint('TOPRIGHT', panel, 'TOPRIGHT', -222, -118)
        panel.rankButton:SetText(T('Змінити ранг'))
        panel.rankButton:SetScript('OnClick', function()
            if panel.member and #getRankTargets(panel.member) > 0 then OpenRankDialog(panel.member) end
        end)
        panel.rankButton:Hide()

        panel.kickButton:Hide()

        local altsPanel = CreateFrame('Frame', nil, panel)
        altsPanel:SetPoint('TOPLEFT', panel, 'TOPLEFT', 14, -412)
        altsPanel:SetSize(872, 134)
        if OldKraken.UIStyle.Panel then
            OldKraken.UIStyle.Panel(altsPanel, 0, 0, 872, 134)
        end
        local altsTitle = altsPanel:CreateFontString(nil, 'OVERLAY', 'GameFontNormal')
        altsTitle:SetPoint('TOPLEFT', altsPanel, 'TOPLEFT', 18, -12)
        altsTitle:SetText(T('Персонажі гравця'))
        if OldKraken.UIStyle.Font then OldKraken.UIStyle.Font(altsTitle, 14, true) end
        if colors.brandGold then altsTitle:SetTextColor(colors.brandGold[1], colors.brandGold[2], colors.brandGold[3]) end

        local altsPrev = CreateFrame('Button', nil, altsPanel, 'UIPanelButtonTemplate')
        OldKraken.UIStyle.Button(altsPrev, nil, {rounded = true})
        altsPrev:SetSize(24, 20)
        altsPrev:SetPoint('TOPRIGHT', altsPanel, 'TOPRIGHT', -82, -10)
        altsPrev:SetText('<')
        altsPrev:Hide()
        panel.altsPrev = altsPrev

        local altsPageText = altsPanel:CreateFontString(nil, 'OVERLAY', 'GameFontHighlightSmall')
        altsPageText:SetPoint('LEFT', altsPrev, 'RIGHT', 6, 0)
        altsPageText:SetWidth(30)
        altsPageText:SetJustifyH('CENTER')
        if OldKraken.UIStyle.Font then OldKraken.UIStyle.Font(altsPageText, 11) end
        if colors.mutedText then altsPageText:SetTextColor(colors.mutedText[1], colors.mutedText[2], colors.mutedText[3]) end
        altsPageText:Hide()
        panel.altsPageText = altsPageText

        local altsNext = CreateFrame('Button', nil, altsPanel, 'UIPanelButtonTemplate')
        OldKraken.UIStyle.Button(altsNext, nil, {rounded = true})
        altsNext:SetSize(24, 20)
        altsNext:SetPoint('LEFT', altsPageText, 'RIGHT', 6, 0)
        altsNext:SetText('>')
        altsNext:Hide()
        panel.altsNext = altsNext

        panel.altsPage = 1
        altsPrev:SetScript('OnClick', function()
            if panel.altsPage and panel.altsPage > 1 and panel.member then
                panel.altsPage = panel.altsPage - 1
                RenderMemberProfile(panel.member)
            end
        end)
        altsNext:SetScript('OnClick', function()
            if panel.member then
                panel.altsPage = (panel.altsPage or 1) + 1
                RenderMemberProfile(panel.member)
            end
        end)

        panel.altRows = {}
        for i = 1, 6 do
            local col = (i - 1) % 2
            local rowIdx = math.floor((i - 1) / 2)
            local x = col == 0 and 18 or 450
            local y = -38 - rowIdx * 29
            local card = CreateFrame('Button', nil, altsPanel)
            card:SetSize(404, 25)
            card:SetPoint('TOPLEFT', altsPanel, 'TOPLEFT', x, y)

            local cardBg = card:CreateTexture(nil, 'BACKGROUND')
            cardBg:SetAllPoints(card)
            cardBg:SetColorTexture(1, 1, 1, 0.025)
            card.bg = cardBg

            local hl = card:CreateTexture(nil, 'HIGHLIGHT')
            hl:SetAllPoints(card)
            hl:SetColorTexture(1, 1, 1, 0.06)

            local dot = card:CreateTexture(nil, 'OVERLAY')
            dot:SetSize(9, 9)
            dot:SetPoint('LEFT', card, 'LEFT', 8, 0)
            card.dot = dot

            local nameLabel = card:CreateFontString(nil, 'OVERLAY', 'GameFontHighlightSmall')
            nameLabel:SetPoint('LEFT', dot, 'RIGHT', 7, 0)
            nameLabel:SetWidth(160)
            nameLabel:SetJustifyH('LEFT')
            if OldKraken.UIStyle.Font then OldKraken.UIStyle.Font(nameLabel, 12, true) end
            card.nameLabel = nameLabel

            local profLabel = card:CreateFontString(nil, 'OVERLAY', 'GameFontHighlightSmall')
            profLabel:SetPoint('LEFT', nameLabel, 'RIGHT', 6, 0)
            profLabel:SetWidth(165)
            profLabel:SetJustifyH('LEFT')
            if OldKraken.UIStyle.Font then OldKraken.UIStyle.Font(profLabel, 11) end
            if colors.mutedText then profLabel:SetTextColor(colors.mutedText[1], colors.mutedText[2], colors.mutedText[3]) end
            card.profLabel = profLabel

            local badge = card:CreateFontString(nil, 'OVERLAY', 'GameFontHighlightSmall')
            badge:SetPoint('RIGHT', card, 'RIGHT', -6, 0)
            badge:SetJustifyH('RIGHT')
            if OldKraken.UIStyle.Font then OldKraken.UIStyle.Font(badge, 11, true) end
            card.badge = badge

            if type(card.RegisterForClicks) == 'function' then card:RegisterForClicks('LeftButtonUp') end
            card:SetScript('OnClick', function(self)
                if self.targetMember and OpenMemberProfile then
                    OpenMemberProfile(self.targetMember)
                end
            end)
            card:Hide()
            panel.altRows[i] = card
        end
        altsPanel:Hide()
        panel.altsPanel = altsPanel

        panel:Hide()
        return panel
    end

    frame.profilePanel = createProfilePanel(frame)
    frame:SetScript('OnShow', function() Roster:ScheduleRefresh(true) end)
    frame.scrollFrame = scroll
    frame.contentFrame = content
    rosterFrame = frame

    UpdateFilterButtonLabels()
    return frame
end

local function setButtonEnabled(btn, enabled)
    if not btn then return end
    if enabled then
        if type(btn.Enable) == 'function' then btn:Enable() end
        if type(btn.SetAlpha) == 'function' then btn:SetAlpha(1) end
    else
        if type(btn.Disable) == 'function' then btn:Disable() end
        if type(btn.SetAlpha) == 'function' then btn:SetAlpha(0.45) end
    end
end

local function formatOfflineDuration(duration)
    if not duration then return nil end
    local parts = {}
    for _, unit in ipairs({{'years', 'р'}, {'months', 'міс'}, {'days', 'д'}, {'hours', 'год'}}) do
        local value = duration[unit[1]]
        if value > 0 then
            parts[#parts + 1] = tostring(value) .. ' ' .. T(unit[2])
            if #parts == 2 then break end
        end
    end
    return #parts > 0 and table.concat(parts, ' ') or T('< 1 год')
end

RenderMemberProfile = function(member)
    if not rosterFrame or not rosterFrame.profilePanel or not member then return end
    local panel = rosterFrame.profilePanel
    panel.member = member
    local colors = OldKraken.UIStyle.Colors or {}
    local classColor = RAID_CLASS_COLORS and RAID_CLASS_COLORS[member.classFile]
    panel.nameText:SetText(member.name or '')
    if classColor then
        panel.nameText:SetTextColor(classColor.r, classColor.g, classColor.b)
    elseif colors.text then
        panel.nameText:SetTextColor(colors.text[1], colors.text[2], colors.text[3])
    end

    local levelPart = string.format(T('Рівень %d'), tonumber(member.level) or 0)
    local classPart = CLASS_NAMES[member.classFile] or member.class or member.classFile or ''
    local rankPart = (type(member.rank) == 'string' and member.rank ~= '') and member.rank or '—'
    panel.metaText:SetText(levelPart .. ' · ' .. classPart .. ' · ' .. rankPart)

    if member.isOnline then
        panel.statusDot:SetTexture('Interface\\AddOns\\OldKraken\\Media\\StatusOnline.tga')
        local zonePart = (type(member.zone) == 'string' and member.zone ~= '') and (' · ' .. member.zone) or ''
        panel.statusText:SetText('|cff69dc8c' .. T('В мережі') .. '|r' .. zonePart)
    else
        panel.statusDot:SetTexture('Interface\\AddOns\\OldKraken\\Media\\StatusOffline.tga')
        local ago = formatOfflineDuration(member.lastOnline)
        panel.statusText:SetText('|cff9aa5b1' .. T('Офлайн') .. (ago and (' · ' .. ago) or '') .. '|r')
    end

    local comm = OldKraken.Communication
    local version = comm and comm.GetRosterVersion and comm:GetRosterVersion(member.name)
    if version then
        panel.addonText:SetText(T('Аддон: ') .. version)
    elseif HasAddon(member.name) then
        panel.addonText:SetText(T('Аддон: ') .. T('активний'))
    else
        panel.addonText:SetText(T('Аддон: ') .. T('Не виявлено'))
    end

    local selfMember = isSelfMember(member.name)
    local spec = comm and comm.GetRosterSpec and comm:GetRosterSpec(member.name)
    if type(spec) == 'table' and spec.icon and type(spec.name) == 'string' and spec.name ~= '' then
        local specLabel = OldKraken.LocalizeSpecName and OldKraken.LocalizeSpecName(spec.name) or spec.name
        panel.specIcon:SetTexture(spec.icon)
        panel.specIcon:Show()
        if type(panel.specName.ClearAllPoints) == 'function' then
            panel.specName:ClearAllPoints()
            panel.specName:SetPoint('TOPLEFT', panel, 'TOPLEFT', 78, -222)
        end
        if type(panel.specPoints.ClearAllPoints) == 'function' then
            panel.specPoints:ClearAllPoints()
            panel.specPoints:SetPoint('TOPLEFT', panel, 'TOPLEFT', 78, -244)
        end
        panel.specName:SetText(specLabel)
        panel.specPoints:SetText(type(spec.points) == 'string' and spec.points ~= '' and (T('Розподіл очок: ') .. spec.points) or '')
    else
        panel.specIcon:SetTexture(nil)
        panel.specIcon:Hide()
        if type(panel.specName.ClearAllPoints) == 'function' then
            panel.specName:ClearAllPoints()
            panel.specName:SetPoint('TOPLEFT', panel, 'TOPLEFT', 32, -222)
        end
        if type(panel.specPoints.ClearAllPoints) == 'function' then
            panel.specPoints:ClearAllPoints()
            panel.specPoints:SetPoint('TOPLEFT', panel, 'TOPLEFT', 32, -244)
        end
        panel.specName:SetText(T('Дані спеціалізації відсутні.'))
        panel.specPoints:SetText(selfMember and T('Відкрийте таланти (N), щоб оновити спек.') or T('Гравець ще не оновив таланти з аддоном.'))
    end

    local firstCraftID = nil
    local workshopReady = isWorkshopAvailable()
    local professions = workshopReady and OldKraken.Workshop:GetMemberProfessions(member.name) or {}
    for _, prow in ipairs(panel.profRows) do prow:Hide() end
    if not workshopReady then
        panel.profEmpty:SetText(T('Дані про професії недоступні.'))
        panel.profEmpty:Show()
    elseif #professions == 0 then
        panel.profEmpty:SetText(T('Професії ще не зафіксовані.'))
        panel.profEmpty:Show()
    else
        panel.profEmpty:Hide()
        for i = 1, math.min(2, #professions) do
            local p = professions[i]
            local prow = panel.profRows[i]
            local pname, picon = OldKraken.Workshop:ProfessionInfo(p.id)
            if not firstCraftID then firstCraftID = p.id end
            prow.memberName = member.name
            prow.professionID = p.id
            prow.icon:SetTexture(picon or 134400)
            local detail = p.native and T('Із ігрового ростера') or (p.rank and (tostring(p.rank) .. '/' .. tostring(p.maximum or '?')) or '')
            prow.text:SetText(pname)
            if prow.value then prow.value:SetText(detail) end
            prow:Show()
        end
    end
    panel.firstCraftProfessionID = firstCraftID

    setButtonEnabled(panel.whisperButton, member.isOnline and not selfMember)
    setButtonEnabled(panel.inviteButton, member.isOnline and not selfMember)
    setButtonEnabled(panel.recipesButton, firstCraftID ~= nil and OldKraken.WorkshopRecipes ~= nil)
    setButtonEnabled(panel.orderButton, not selfMember and OldKraken.WorkshopOrders ~= nil)
    setButtonEnabled(panel.copyButton, true)
    if type(panel.whisperButton.SetShown) == 'function' then panel.whisperButton:SetShown(not selfMember) end
    if type(panel.inviteButton.SetShown) == 'function' then panel.inviteButton:SetShown(not selfMember) end
    if type(panel.orderButton.SetShown) == 'function' then panel.orderButton:SetShown(not selfMember) end
    if type(panel.recipesButton.ClearAllPoints) == 'function' then
        panel.recipesButton:ClearAllPoints()
        panel.recipesButton:SetPoint('TOPLEFT', panel, 'TOPLEFT', selfMember and 32 or 350, -344)
    end
    if type(panel.copyButton.ClearAllPoints) == 'function' then
        panel.copyButton:ClearAllPoints()
        panel.copyButton:SetPoint('TOPLEFT', panel, 'TOPLEFT', selfMember and 222 or 730, -344)
    end

    local altsMod = OldKraken.GuildRosterAlts
    local altGroup = nil
    local rosterLookup = nil
    if altsMod and type(altsMod.GetMemberGroup) == 'function' then
        rosterLookup = {}
        for i = 1, #rosterData do
            local rm = rosterData[i]
            if rm and type(rm.name) == 'string' and rm.name ~= '' then
                local short = rm.name:match('^([^%-]+)') or rm.name
                rosterLookup[short] = rm
            end
        end
        altGroup = altsMod:GetMemberGroup(member.name, rosterLookup)
    end

    local memberShort = type(member.name) == 'string' and (member.name:match('^([^%-]+)') or member.name) or ''
    if panel.altSummaryText then
        if altGroup and altGroup.main then
            local altCount = math.max(0, #altGroup.members - 1)
            if altGroup.main == memberShort then
                panel.altSummaryText:SetText('|cffe0b052' .. string.format(T('Мейн · %d тв.'), altCount) .. '|r')
            else
                panel.altSummaryText:SetText('|cff9aa5b1' .. string.format(T('Мейн: %s'), altGroup.main) .. '|r')
            end
        else
            panel.altSummaryText:SetText('')
        end
    end

    if panel.makeMainButton then
        local showMakeMain = selfMember and altGroup and altGroup.main ~= memberShort
        if type(panel.makeMainButton.SetShown) == 'function' then
            panel.makeMainButton:SetShown(showMakeMain and true or false)
        end
    end
    if panel.kickButton then
        local canKick = CanKickMember(member)
        setButtonEnabled(panel.kickButton, canKick)
        if type(panel.kickButton.SetShown) == 'function' then
            panel.kickButton:SetShown(canKick)
        end
    end
    if panel.rankButton then
        local canChangeRank = #getRankTargets(member) > 0
        setButtonEnabled(panel.rankButton, canChangeRank)
        if type(panel.rankButton.SetShown) == 'function' then
            panel.rankButton:SetShown(canChangeRank)
        end
    end

    if panel.altsPanel and panel.altRows then
        if altGroup and #altGroup.members >= 2 then
            local colors = OldKraken.UIStyle and OldKraken.UIStyle.Colors or {}
            local gold = colors.brandGold or {0.88, 0.69, 0.32}
            local muted = colors.mutedText or {0.63, 0.67, 0.73}
            local perPage = #panel.altRows
            local totalPages = math.max(1, math.ceil(#altGroup.members / perPage))
            if panel.altsMemberName ~= member.name then
                panel.altsMemberName = member.name
                panel.altsPage = 1
            end
            local curPage = math.min(totalPages, math.max(1, panel.altsPage or 1))
            panel.altsPage = curPage
            local offset = (curPage - 1) * perPage

            if panel.altsPrev and panel.altsNext and panel.altsPageText then
                local showPager = totalPages > 1
                if type(panel.altsPrev.SetShown) == 'function' then panel.altsPrev:SetShown(showPager) end
                if type(panel.altsNext.SetShown) == 'function' then panel.altsNext:SetShown(showPager) end
                if type(panel.altsPageText.SetShown) == 'function' then panel.altsPageText:SetShown(showPager) end
                if showPager then
                    panel.altsPageText:SetText(tostring(curPage) .. '/' .. tostring(totalPages))
                    if type(panel.altsPrev.SetEnabled) == 'function' then panel.altsPrev:SetEnabled(curPage > 1) end
                    if type(panel.altsNext.SetEnabled) == 'function' then panel.altsNext:SetEnabled(curPage < totalPages) end
                end
            end

            local shownCount = math.min(perPage, #altGroup.members - offset)
            for i = 1, shownCount do
                local altName = altGroup.members[offset + i]
                local rm = rosterLookup and rosterLookup[altName]
                local card = panel.altRows[i]
                card.targetMember = rm
                if rm and rm.isOnline then
                    card.dot:SetTexture('Interface\\AddOns\\OldKraken\\Media\\StatusOnline.tga')
                else
                    card.dot:SetTexture('Interface\\AddOns\\OldKraken\\Media\\StatusOffline.tga')
                end
                local lvlText = (rm and tonumber(rm.level) and rm.level > 0) and (tostring(rm.level) .. ' ') or ''
                card.nameLabel:SetText(lvlText .. altName)
                local cc = rm and rm.classFile and RAID_CLASS_COLORS and RAID_CLASS_COLORS[rm.classFile]
                if cc then
                    card.nameLabel:SetTextColor(cc.r, cc.g, cc.b)
                else
                    card.nameLabel:SetTextColor(0.93, 0.94, 0.96)
                end

                local profText = ''
                if workshopReady and rm then
                    local aprofs = OldKraken.Workshop:GetMemberProfessions(rm.name)
                    if type(aprofs) == 'table' and #aprofs > 0 then
                        local names = {}
                        for pIdx = 1, math.min(2, #aprofs) do
                            local pn = OldKraken.Workshop:ProfessionInfo(aprofs[pIdx].id)
                            if pn and pn ~= '' then names[#names + 1] = pn end
                        end
                        profText = table.concat(names, ', ')
                    end
                end
                card.profLabel:SetText(profText)

                local isMainAlt = (altName == altGroup.main)
                card.badge:SetText(isMainAlt and T('Мейн') or T('Твінк'))
                if isMainAlt then
                    card.badge:SetTextColor(gold[1], gold[2], gold[3])
                else
                    card.badge:SetTextColor(muted[1], muted[2], muted[3])
                end
                if card.bg then
                    if altName == memberShort then
                        local sel = colors.sel or {0.102, 0.141, 0.302, 1}
                        card.bg:SetColorTexture(sel[1], sel[2], sel[3], 0.75)
                    else
                        card.bg:SetColorTexture(1, 1, 1, 0.025)
                    end
                end
                card:Show()
            end
            for i = shownCount + 1, perPage do
                local card = panel.altRows[i]
                card.targetMember = nil
                card:Hide()
            end
            panel.altsPanel:Show()
        else
            for _, card in ipairs(panel.altRows) do
                card.targetMember = nil
                card:Hide()
            end
            panel.altsPanel:Hide()
        end
    end
end

OpenMemberProfile = function(member)
    if not member or not rosterFrame or not rosterFrame.profilePanel then return end
    if not selectedProfileName and rosterFrame.scrollFrame and type(rosterFrame.scrollFrame.GetVerticalScroll) == 'function' then
        savedScrollOffset = tonumber((rosterFrame.scrollFrame:GetVerticalScroll())) or 0
    end
    selectedProfileName = member.name
    if rosterFrame.scrollFrame then rosterFrame.scrollFrame:Hide() end
    if rosterFrame.emptyText then rosterFrame.emptyText:Hide() end
    if rosterFrame.emptyReset then rosterFrame.emptyReset:Hide() end
    if rosterFrame.totalChip and type(rosterFrame.totalChip.Hide) == 'function' then rosterFrame.totalChip:Hide() end
    if rosterFrame.onlineChip and type(rosterFrame.onlineChip.Hide) == 'function' then rosterFrame.onlineChip:Hide() end
    if rosterFrame.shownChip and type(rosterFrame.shownChip.Hide) == 'function' then rosterFrame.shownChip:Hide() end
    RenderMemberProfile(member)
    rosterFrame.profilePanel:Show()
end

CloseMemberProfile = function()
    selectedProfileName = nil
    if not rosterFrame then return end
    if rosterFrame.profilePanel then rosterFrame.profilePanel:Hide() end
    if rosterFrame.totalChip and type(rosterFrame.totalChip.Show) == 'function' then rosterFrame.totalChip:Show() end
    if rosterFrame.onlineChip and type(rosterFrame.onlineChip.Show) == 'function' then rosterFrame.onlineChip:Show() end
    if rosterFrame.shownChip and type(rosterFrame.shownChip.Show) == 'function' then rosterFrame.shownChip:Show() end
    if rosterFrame.scrollFrame then
        rosterFrame.scrollFrame:Show()
        if type(rosterFrame.scrollFrame.SetVerticalScroll) == 'function' then
            rosterFrame.scrollFrame:SetVerticalScroll(savedScrollOffset or 0)
        end
    end
    Roster:Render()
end

local function HandleRowClick(row, mouseButton)
    if not row or not row.member then return end
    if mouseButton == 'LeftButton' then
        if OpenMemberProfile then OpenMemberProfile(row.member) end
    else
        ShowMemberMenu(row)
    end
end

local function CreateRow(index, parent)
    local row = CreateFrame("Button", nil, parent)
    row:RegisterForClicks('LeftButtonUp', 'RightButtonUp')
    row:SetScript('OnClick', HandleRowClick)
    row:SetSize(CONTENT_WIDTH, ROW_HEIGHT)
    row:SetPoint("TOPLEFT", parent, "TOPLEFT", 0, -((index - 1) * ROW_HEIGHT))
    local zebra = OldKraken.UIStyle.Colors and OldKraken.UIStyle.Colors.zebra or {1, 1, 1, 0.035}
    local stripe = row:CreateTexture(nil, "BACKGROUND")
    stripe:SetAllPoints(row)
    stripe:SetColorTexture(unpack(zebra))
    stripe:SetShown(index % 2 == 0)
    row.stripe = stripe
    local hoverColor = OldKraken.UIStyle.Colors and OldKraken.UIStyle.Colors.actionBlue or {0.24, 0.38, 0.75, 0.24}
    local rowHighlight = row:CreateTexture(nil, "HIGHLIGHT")
    rowHighlight:SetAllPoints(row)
    rowHighlight:SetColorTexture(hoverColor[1], hoverColor[2], hoverColor[3], 0.16)
    row:SetHighlightTexture(rowHighlight)

    local columns = {
        { x = 40, width = 175 },
        { x = 225, width = 105 },
        { x = 340, width = 44 },
        { x = 394, width = 80 },
        { x = 484, width = 168 },
        { x = 662, width = 96 },
        { x = 766, width = 104 },
    }

    row.cells = {}
    for cellIndex, column in ipairs(columns) do
        local cell = row:CreateFontString(nil, "OVERLAY", "GameFontHighlight")
        cell:SetPoint("LEFT", row, "LEFT", column.x, 0)
        cell:SetWidth(column.width)
        cell:SetHeight(ROW_HEIGHT)
        cell:SetJustifyH("LEFT")
        cell:SetWordWrap(false)
        if OldKraken.UIStyle.Font then OldKraken.UIStyle.Font(cell, 13, column.bold) end
        row.cells[cellIndex] = cell
    end
    row.onlineDot = row:CreateTexture(nil, 'OVERLAY')
    row.specIcon = row:CreateTexture(nil, 'OVERLAY')
    row.specIcon:SetSize(14, 14); row.specIcon:SetPoint('LEFT', row, 'LEFT', 374, 0); row.specIcon:Hide()
    row.onlineDot:SetPoint('LEFT', row, 'LEFT', 14, 0)
    row.onlineDot:SetWidth(8)
    row.onlineDot:SetHeight(8)
    row.addonDot = row:CreateTexture(nil, 'OVERLAY')
    row.addonDot:SetSize(8, 8); row.addonDot:SetPoint('LEFT', row, 'LEFT', 766, 0)
    if OldKraken.UIStyle.PillBadge then
        row.versionBadge = OldKraken.UIStyle.PillBadge(row, '', 'neutral', {
            width = 90, height = 19, fontSize = 11, rounded = true,
            customColors = {success = {0.349, 0.902, 0.502, 1}}
        })
        row.versionBadge:SetPoint('LEFT', row, 'LEFT', 766, 0)
        row.versionBadge:Hide()
    end
    row.cellHovers = {}
    for _, cellIndex in ipairs({1, 2, 4, 5, 7}) do
        local hover = CreateFrame('Button', nil, row)
        hover:RegisterForClicks('LeftButtonUp', 'RightButtonUp')
        hover:SetScript('OnClick', function(_, mouseButton) HandleRowClick(row, mouseButton) end)
        if cellIndex == 4 then hover:ClearAllPoints(); hover:SetPoint('LEFT', row, 'LEFT', 374, 0); hover:SetSize(80, ROW_HEIGHT)
        else hover:SetAllPoints(row.cells[cellIndex]) end
        hover:EnableMouse(true)
        hover.cell = row.cells[cellIndex]
        hover:SetScript('OnEnter', function(self)
            if not GameTooltip or not self.fullText or self.fullText == '' then return end
            if self.onlyIfTruncated and self.cell and type(self.cell.IsTruncated) == 'function' and not self.cell:IsTruncated() then
                return
            end
            if self.requireSpec and not self.hasSpec then
                return
            end
            GameTooltip:SetOwner(self, 'ANCHOR_RIGHT'); GameTooltip:SetText(self.fullText); GameTooltip:Show()
        end)
        hover:SetScript('OnLeave', function() if GameTooltip then GameTooltip:Hide() end end)
        row.cellHovers[cellIndex] = hover
    end

    row.professions = {}
    for i=1,2 do
        local icon=CreateFrame('Button',nil,row)
        icon:SetSize(20,20); icon:SetPoint('LEFT',row,'LEFT',662+(i-1)*24,0)
        icon.texture=icon:CreateTexture(nil,'ARTWORK'); icon.texture:SetAllPoints(icon)
        icon:SetScript('OnClick',function(self)
            if self.memberName and self.professionID and OldKraken.WorkshopRecipes then
                OldKraken.WorkshopRecipes:ShowMemberProfession(self.memberName,self.professionID)
            end
        end)
        icon:SetScript('OnEnter',function(self)
            if not GameTooltip or not self.professionID or not OldKraken.Workshop then return end
            local name=OldKraken.Workshop:ProfessionInfo(self.professionID)
            GameTooltip:SetOwner(self,'ANCHOR_RIGHT'); GameTooltip:SetText(name)
            if self.native then GameTooltip:AddLine(T('Професія з ігрового ростера; рівень і рецепти невідомі.'),1,1,1,true)
            elseif self.rank then
                GameTooltip:AddLine(T('Рівень: ')..tostring(self.rank)..'/'..tostring(self.maximum or '?'),1,1,1)
                if self.relayed then GameTooltip:AddLine(T('Отримано через гільдію'),1,1,1) end
                if type(self.updated)=='number' and type(GetServerTime)=='function' and GetServerTime()-self.updated>604800 then GameTooltip:AddLine(T('Дані застарілі'),1,0.7,0.25) end
            end
            GameTooltip:AddLine(T('Натисніть, щоб переглянути збережені рецепти.'),0.6,0.9,1,true)
            GameTooltip:Show()
        end)
        icon:SetScript('OnLeave',function() if GameTooltip then GameTooltip:Hide() end end)
        icon:Hide(); row.professions[i]=icon
    end

    rowFrames[index] = row
    return row
end

local function ActiveFilterDescription()
    local parts = {}
    if statsDrilldown and statsDrilldown.label then
        parts[#parts + 1] = T("Статистика: ") .. statsDrilldown.label
    end
    if (settings.search or "") ~= "" then
        parts[#parts + 1] = T("пошук: ") .. settings.search
    end
    if not statsDrilldown and settings.status and settings.status ~= "all" then
        parts[#parts + 1] = STATUS_LABELS[settings.status] or settings.status
    end
    if not statsDrilldown and settings.class and settings.class ~= "ALL" then
        parts[#parts + 1] = ClassLabel(settings.class)
    end
    if addonFilter == "yes" then
        parts[#parts + 1] = T("аддон: є")
    elseif addonFilter == "unknown" then
        parts[#parts + 1] = T("аддон: не виявлено")
    elseif IsAlphaVersionFilterEnabled() and type(addonFilter) == "string" and addonFilter:sub(1, 4) == "ver:" then
        parts[#parts + 1] = T("версія: ") .. addonFilter:sub(5)
    end
    if #parts == 0 then
        return nil
    end
    return table.concat(parts, ", ")
end

local function UpdateSummary()
    local total = #rosterData
    local online = 0
    for _, member in ipairs(rosterData) do
        if member.isOnline then
            online = online + 1
        end
    end

    if rosterFrame.totalChip then
        rosterFrame.totalChip:SetLabel(string.format(T("Учасників %d"), total))
    end
    if rosterFrame.onlineChip then
        rosterFrame.onlineChip:SetLabel(string.format(T("Онлайн |cff69dc8c%d|r"), online))
    end
    if rosterFrame.shownChip then
        rosterFrame.shownChip:SetLabel(string.format(T("Показано %d"), #filteredData))
    end

    local hasDrilldown = statsDrilldown ~= nil
    if rosterFrame.backToStatsButton then
        rosterFrame.backToStatsButton:SetShown(hasDrilldown)
    end
    if rosterFrame.summaryText then
        rosterFrame.summaryText:ClearAllPoints()
        rosterFrame.summaryText:SetPoint("TOPLEFT", rosterFrame, "TOPLEFT", 14, -582)
        if hasDrilldown and rosterFrame.backToStatsButton then
            rosterFrame.summaryText:SetPoint("RIGHT", rosterFrame.backToStatsButton, "LEFT", -8, 0)
        elseif rosterFrame.exportButton then
            rosterFrame.summaryText:SetPoint("RIGHT", rosterFrame.exportButton, "LEFT", -8, 0)
        end
    end

    local activeFilter = ActiveFilterDescription()
    if activeFilter then
        rosterFrame.summaryText:SetText(string.format(
            T("Показано %d з %d · фільтр «%s» увімкнено"),
            #filteredData, total, activeFilter
        ))
    else
        rosterFrame.summaryText:SetText(string.format(
            T("Показано %d з %d"),
            #filteredData, total
        ))
    end
end

local lastVisibleFirst, lastVisibleCount, lastVisibleTotal

local function runRender(self)
    if not GetSettings() then
        return
    end

    if not rosterFrame then
        CreateRosterWindow()
    end

    local perf = OldKraken and OldKraken.perfEnabled and type(debugprofilestop) == 'function' and type(OldKraken.PerfRecord) == 'function'
    local tFilter = perf and debugprofilestop() or nil
    local query = utf8Lower(settings.search or "")
    local hasQuery = query ~= ""
    local statusFilter = (statsDrilldown and statsDrilldown.status) or settings.status
    local classFilter = statsDrilldown and (statsDrilldown.class or "ALL") or settings.class
    local activeRank = statsDrilldown and statsDrilldown.rank or (rankFilter ~= 'all' and rankFilter or nil)
    local minLvl = statsDrilldown and statsDrilldown.minLevel or minLevelFilter
    local maxLvl = statsDrilldown and statsDrilldown.maxLevel or maxLevelFilter
    local activeInactivity = inactivityFilter ~= 'all' and inactivityFilter or nil
    local activeAddon = addonFilter ~= 'all' and addonFilter or nil
    local addonVer = activeAddon and activeAddon:sub(1, 4) == 'ver:' and activeAddon:sub(5) or nil
    local alphaVerEnabled = addonVer and IsAlphaVersionFilterEnabled() or false

    filteredData = {}
    for _, member in ipairs(rosterData) do
        local ok = true
        if hasQuery then
            local hit = string.find(member.nameLower or "", query, 1, true)
                or string.find(member.zoneLower or "", query, 1, true)
                or string.find(member.rankLower or "", query, 1, true)
                or string.find(member.publicNoteLower or "", query, 1, true)
            if not hit then ok = false end
        end
        if ok and statusFilter == "online" and not member.isOnline then
            ok = false
        elseif ok and statusFilter == "offline" and member.isOnline then
            ok = false
        end
        if ok and classFilter ~= "ALL" and member.classFile ~= classFilter then
            ok = false
        end
        if ok and activeRank then
            local memberRankKey = member.rankIndex ~= nil and ('i:' .. tostring(member.rankIndex)) or (member.rank and ('n:' .. member.rank) or nil)
            if memberRankKey ~= activeRank then ok = false end
        end
        if ok and minLvl and (tonumber(member.level) or 0) < minLvl then
            ok = false
        end
        if ok and maxLvl and (tonumber(member.level) or 0) > maxLvl then
            ok = false
        end
        if ok and activeInactivity then
            if member.isOnline or not matchesInactivityFilter(member.lastOnline, activeInactivity) then
                ok = false
            end
        end
        if ok and activeAddon then
            if addonVer then
                if alphaVerEnabled and GetAddonVersion(member.name) ~= addonVer then ok = false end
            else
                local installed = HasAddon(member.name)
                if activeAddon == 'yes' and not installed then ok = false
                elseif activeAddon == 'unknown' and installed then ok = false end
            end
        end
        if ok then
            filteredData[#filteredData + 1] = member
        end
    end
    if tFilter then OldKraken:PerfRecord('roster.filter', debugprofilestop() - tFilter, #rosterData) end
    local tSort = perf and debugprofilestop() or nil
    table.sort(filteredData, SortMembers)
    if tSort then OldKraken:PerfRecord('roster.sort', debugprofilestop() - tSort, #filteredData) end

    UpdateSummary()
    UpdateFilterButtonLabels()
    UpdateSortHeaders()

    if selectedProfileName then
        lastVisibleFirst, lastVisibleCount, lastVisibleTotal = nil, nil, nil
        local found
        for _, member in ipairs(rosterData) do
            if member.name == selectedProfileName then
                found = member
                break
            end
        end
        if found then
            RenderMemberProfile(found)
            return
        end
        CloseMemberProfile()
        return
    end

    self:RenderVisible()
    if statsPanel and type(statsPanel.IsShown) == 'function' and statsPanel:IsShown() then
        renderStatsPanel()
    end
end

local function sanitizeTsvCell(value)
    local s = tostring(value or '')
    s = string.gsub(s, '[\t\r\n]+', ' ')
    if string.match(s, '^%s*[=+%-@]') then
        s = "'" .. s
    end
    return s
end

function Roster:BuildExportTSV(list)
    local rows = list or filteredData
    local altsMod = OldKraken.GuildRosterAlts
    local altLookup = (altsMod and type(altsMod.GetMemberGroup) == 'function') and buildRosterLookup() or nil
    local includeOfficer = type(CanViewOfficerNote) == 'function' and CanViewOfficerNote() == true
    local headers = {
        T("Ім'я"),
        T("Тип"),
        T("Мейн"),
        T("Ранг"),
        T("Рівень"),
        T("Клас"),
        T("Локація"),
        T("Статус"),
        T("Офлайн"),
        T("Нотатка"),
    }
    if includeOfficer then
        headers[#headers + 1] = T("Офіцерська нотатка")
    end
    local lines = { table.concat(headers, '\t') }
    for _, member in ipairs(rows) do
        local short = stripRealmName(member.name)
        local altType, mainName = '', ''
        if altLookup and altsMod then
            local grp = altsMod:GetMemberGroup(member.name, altLookup)
            if grp then
                altType = (grp.main == short) and T("Мейн") or T("Твінк")
                mainName = grp.main or ''
            end
        end
        local statusLabel = member.isOnline and T("Онлайн") or T("Офлайн")
        local offlineLabel = (not member.isOnline and member.lastOnline) and formatOfflineDuration(member.lastOnline) or ''
        local cells = {
            sanitizeTsvCell(member.name),
            sanitizeTsvCell(altType),
            sanitizeTsvCell(mainName),
            sanitizeTsvCell(member.rank or ''),
            sanitizeTsvCell(member.level or ''),
            sanitizeTsvCell(ClassLabel(member.classFile) or member.class or ''),
            sanitizeTsvCell(member.zone or ''),
            sanitizeTsvCell(statusLabel),
            sanitizeTsvCell(offlineLabel),
            sanitizeTsvCell(member.publicNote or ''),
        }
        if includeOfficer then
            cells[#cells + 1] = sanitizeTsvCell(member.officerNote or '')
        end
        lines[#lines + 1] = table.concat(cells, '\t')
    end
    return table.concat(lines, '\n')
end

function Roster:Render()
    local t0 = OldKraken and OldKraken.perfEnabled and type(debugprofilestop) == 'function' and debugprofilestop() or nil
    runRender(self)
    if rosterFrame and type(rosterFrame.massRankSubTab) == 'table' and type(rosterFrame.massRankSubTab.SetShown) == 'function' then
        local canMass = hasNativeGuildRankPermission('promote') or hasNativeGuildRankPermission('demote')
        rosterFrame.massRankSubTab:SetShown(canMass)
        if not canMass and massRankPanel and massRankPanel:IsShown() and rosterFrame.showRosterTab then
            rosterFrame.showRosterTab()
        end
    end
    if t0 and OldKraken.PerfRecord then OldKraken:PerfRecord('roster.render', debugprofilestop() - t0) end
end

function Roster:RenderVisible(scrollOnly)
    if not rosterFrame or drawing then return end
    local t0 = OldKraken and OldKraken.perfEnabled and type(debugprofilestop) == 'function' and debugprofilestop() or nil
    drawing = true
    local content = rosterFrame.contentFrame
    local scroll = rosterFrame.scrollFrame
    local viewport = tonumber((scroll:GetHeight())) or 440
    if viewport <= 0 then viewport = 440 end
    local total = #filteredData
    local fullHeight = total * ROW_HEIGHT
    content:SetHeight(math.max(1, fullHeight))
    local scrollBar = _G.OldKrakenRosterScrollFrameScrollBar
    if type(scrollBar) == 'table' and scrollBar.SetShown then
        scrollBar:SetShown(fullHeight > viewport)
    end
    if rosterFrame.emptyText then rosterFrame.emptyText:SetShown(total == 0) end
    if rosterFrame.emptyReset then rosterFrame.emptyReset:SetShown(total == 0) end
    local offset = math.max(0, math.min(tonumber((scroll:GetVerticalScroll())) or 0, math.max(0, total * ROW_HEIGHT - viewport)))
    if offset ~= (tonumber((scroll:GetVerticalScroll())) or 0) then scroll:SetVerticalScroll(offset) end
    local first = math.floor(offset / ROW_HEIGHT) + 1
    local count = math.max(0, math.min(math.ceil(viewport / ROW_HEIGHT) + 1, total - first + 1))
    if scrollOnly and first == lastVisibleFirst and count == lastVisibleCount and total == lastVisibleTotal then
        drawing = false
        if t0 and OldKraken.PerfRecord then OldKraken:PerfRecord('roster.visible', debugprofilestop() - t0, 0) end
        return
    end
    lastVisibleFirst, lastVisibleCount, lastVisibleTotal = first, count, total
    local comm = OldKraken.Communication
    local localVersion = comm and comm.GetLocalVersion and comm:GetLocalVersion()
    for index = 1, count do
        local dataIndex = first + index - 1
        local member = filteredData[dataIndex]
        local row = rowFrames[index] or CreateRow(index, content)
        row:ClearAllPoints()
        row:SetPoint('TOPLEFT', content, 'TOPLEFT', 0, -((dataIndex - 1) * ROW_HEIGHT))
        if row.stripe then row.stripe:SetShown(dataIndex % 2 == 0) end
        row.member = member
        local cells = row.cells
        row.specIcon:SetTexture(nil); row.specIcon:Hide()
        local spec = comm and comm.GetRosterSpec and comm:GetRosterSpec(member.name)
        cells[4]:ClearAllPoints()
        if spec and spec.icon then
            row.specIcon:SetTexture(spec.icon); row.specIcon:Show()
            cells[4]:SetPoint('LEFT', row, 'LEFT', 392, 0); cells[4]:SetWidth(62)
        else
            cells[4]:SetPoint('LEFT', row, 'LEFT', 374, 0); cells[4]:SetWidth(80)
        end

        cells[7]:Show()
        row.cellHovers[7]:Show()

        if HasAddon(member.name) then
            cells[7]:SetTextColor(0.25, 1, 0.25)
        else
            local muted = OldKraken.UIStyle.Colors and OldKraken.UIStyle.Colors.mutedText or {0.63, 0.67, 0.73}
            cells[7]:SetTextColor(muted[1], muted[2], muted[3])
        end
        local version = comm and comm.GetRosterVersion and comm:GetRosterVersion(member.name)
        local comparison = version and comm.CompareVersions and comm:CompareVersions(version, localVersion)
        row.addonDot:SetTexture(HasAddon(member.name) and 'Interface\\AddOns\\OldKraken\\Media\\StatusOnline.tga' or 'Interface\\AddOns\\OldKraken\\Media\\StatusOffline.tga')
        local badgeKind = 'neutral'
        local versionStatus = T('Версію не передано; оновіть аддон учасника та натисніть «Оновити».')
        if comparison == -1 then
            cells[7]:SetTextColor(1, 0.55, 0.15); versionStatus = T('Застаріла: версія старіша за вашу.'); badgeKind = 'warning'
        elseif comparison == 1 then
            cells[7]:SetTextColor(0.3, 0.8, 1); versionStatus = T('Новіша за вашу версію.'); badgeKind = 'info'
        elseif comparison == 0 and version:match('%+g%x+$') and localVersion and localVersion:match('%+g%x+$') and version~=localVersion then
            cells[7]:SetTextColor(1, 0.76, 0.42); versionStatus = T('Однакова версія, але різні Git-збірки.'); badgeKind = 'warning'
        elseif comparison == 0 and localVersion and version~=localVersion and ((version:match('%+g%x+$') and not localVersion:match('%+g%x+$')) or (localVersion:match('%+g%x+$') and not version:match('%+g%x+$'))) then
            cells[7]:SetTextColor(0.7, 0.7, 0.7); versionStatus = T('Неможливо порівняти Git-збірки: в однієї немає ідентифікатора.'); badgeKind = 'neutral'
        elseif comparison == 0 then
            cells[7]:SetTextColor(0.25, 1, 0.25); versionStatus = T('Така сама версія, як у вас.'); badgeKind = 'success'
        elseif version then
            cells[7]:SetTextColor(0.7, 0.7, 0.7)
            versionStatus = T('Не вдалося порівняти номер версії.')
        end
        cells[7]:SetText(version or '—')
        if row.versionBadge then
            if version then
                row.addonDot:Hide()
                row.versionBadge:SetKind(badgeKind)
                row.versionBadge:Show()
                cells[7]:ClearAllPoints()
                cells[7]:SetPoint('CENTER', row.versionBadge, 'CENTER', 0, 0)
                cells[7]:SetWidth(84)
                cells[7]:SetJustifyH('CENTER')
                if OldKraken.UIStyle.Font then OldKraken.UIStyle.Font(cells[7], 11, false) end
            else
                row.addonDot:Hide()
                row.versionBadge:Hide()
                cells[7]:ClearAllPoints()
                cells[7]:SetPoint('LEFT', row, 'LEFT', 768, 0)
                cells[7]:SetWidth(84)
                cells[7]:SetJustifyH('LEFT')
                if OldKraken.UIStyle.Font then OldKraken.UIStyle.Font(cells[7], 13, false) end
            end
        end
        row.cellHovers[7].fullText = (version or T('Невідомо')) .. '\n' .. versionStatus
        cells[1]:SetText(SafeText(member.name))
        cells[2]:SetText(SafeText(member.rank))
        cells[3]:SetText(SafeText(member.level))
        local hasClass = (member.classFile ~= nil and member.classFile ~= "") or (member.class ~= nil and member.class ~= "")
        local classText = hasClass and ClassLabel(member.classFile, member.class) or "-"
        cells[4]:SetText(classText)
        local offlineText = not member.isOnline and formatOfflineDuration(member.lastOnline)
        local zoneText = SafeText(member.zone)
        local locationText = offlineText and (T('Офлайн') .. ' · ' .. offlineText) or zoneText
        cells[5]:SetText(locationText)
        row.onlineDot:SetTexture(member.isOnline and 'Interface\\AddOns\\OldKraken\\Media\\StatusOnline.tga' or 'Interface\\AddOns\\OldKraken\\Media\\StatusOffline.tga')
        row.cellHovers[1].onlyIfTruncated = true
        row.cellHovers[1].fullText = SafeText(member.name)
        row.cellHovers[2].onlyIfTruncated = true
        row.cellHovers[2].fullText = SafeText(member.rank)
        row.cellHovers[4].requireSpec = true
        row.cellHovers[4].hasSpec = (spec and spec.name) and true or false
        row.cellHovers[4].fullText = classText
        if spec and spec.name then row.cellHovers[4].fullText = row.cellHovers[4].fullText .. '\n' .. (OldKraken.LocalizeSpecName and OldKraken.LocalizeSpecName(spec.name) or spec.name) end
        row.cellHovers[5].onlyIfTruncated = true
        row.cellHovers[5].fullText = offlineText and (T('Офлайн') .. ': ' .. offlineText .. (zoneText ~= '' and ('\n' .. zoneText) or '')) or zoneText

        local classColor = member.classFile and RAID_CLASS_COLORS and RAID_CLASS_COLORS[member.classFile]
        if classColor then
            cells[1]:SetTextColor(classColor.r, classColor.g, classColor.b)
            cells[4]:SetTextColor(classColor.r, classColor.g, classColor.b)
        else
            cells[1]:SetTextColor(1, 1, 1)
            cells[4]:SetTextColor(1, 1, 1)
        end

        row:Show()
        if row.versionBadge then
            if version then
                row.versionBadge:Show()
            else
                row.versionBadge:Hide()
            end
        end
        local professions=OldKraken.Workshop and OldKraken.Workshop:GetMemberProfessions(member.name) or {}
        if #professions==0 then
            local muted = OldKraken.UIStyle.Colors and OldKraken.UIStyle.Colors.mutedText
            cells[6]:SetText('—')
            if muted then cells[6]:SetTextColor(muted[1], muted[2], muted[3]) else cells[6]:SetTextColor(0.55, 0.55, 0.55) end
            cells[6]:Show()
        else
            cells[6]:Hide()
        end
        for i,icon in ipairs(row.professions) do
            local profession=professions[i]
            if profession then
                local _,texture=OldKraken.Workshop:ProfessionInfo(profession.id)
                icon.professionID,icon.memberName,icon.native,icon.rank,icon.maximum,icon.updated,icon.relayed=profession.id,member.name,profession.native,profession.rank,profession.maximum,profession.timestamp,profession.relayed
                icon.texture:SetTexture(texture); icon.texture:SetAlpha(profession.native and 0.55 or 1); icon:Show()
            else icon.professionID=nil; icon:Hide() end
        end
    end

    for index = count + 1, #rowFrames do
        rowFrames[index].member = nil
        rowFrames[index]:Hide()
    end
    drawing = false
    if t0 and OldKraken.PerfRecord then OldKraken:PerfRecord('roster.visible', debugprofilestop() - t0, count) end
end

local function Pack(...) return {n = select('#', ...), ...} end

local seenLevelGuild = nil
local seenLevels = {}
local notifiedLevel60 = {}

local function checkLevel60Transition(guildName, name, lvl, classFileName)
    if type(name) ~= 'string' or name == '' or type(lvl) ~= 'number' or lvl <= 0 then return end
    if guildName ~= seenLevelGuild then
        seenLevelGuild = guildName
        seenLevels = {}
        notifiedLevel60 = {}
    end
    local prevLevel = seenLevels[name]
    if prevLevel and prevLevel > 0 and prevLevel < 60 and lvl == 60 and not notifiedLevel60[name] then
        notifiedLevel60[name] = true
        local settings = OldKraken.DB and OldKraken.DB.settings
        if type(settings) ~= 'table' or settings.guildLevel60Alerts ~= false then
            local emblem = OldKraken.UIStyle and type(OldKraken.UIStyle.EmblemPath) == 'function' and OldKraken.UIStyle.EmblemPath()
                or 'Interface\\AddOns\\OldKraken\\Media\\OldKrakenEmblem.tga'
            local classColor = type(classFileName) == 'string' and RAID_CLASS_COLORS and RAID_CLASS_COLORS[classFileName]
            local shortName = name:match('^([^%-]+)') or name
            local coloredName = (classColor and classColor.r and classColor.g and classColor.b)
                and string.format('|cff%02x%02x%02x%s|r', math.floor(classColor.r * 255), math.floor(classColor.g * 255), math.floor(classColor.b * 255), shortName)
                or shortName
            local msg = string.format('|T%s:14:14:0:0|t %s', emblem, string.format(T('Вітаємо! %s досяг(ла) |cffe0b05260|r рівня!'), coloredName))
            if OldKraken.Print then OldKraken:Print(msg) end
        end
    end
    seenLevels[name] = lvl
end

function Roster:Load()
    local t0 = OldKraken and OldKraken.perfEnabled and type(debugprofilestop) == 'function' and debugprofilestop() or nil
    pendingLoad, pendingRender = false, false
    if OldKraken.Workshop then OldKraken.Workshop:RefreshNativeProfessions() end
    local total = GetNumGuildMembers()
    total = tonumber(total) or 0

    rosterData = {}
    cachedGuildRanks = nil
    local completeScan = total > 0
    local currentGuildName = type(GetGuildInfo) == 'function' and GetGuildInfo('player') or nil

    for index = 1, total do
        local name, rankName, rankIndex, level, className, zone,
            publicNote, officerNote, isOnline, status, classFileName = GetGuildRosterInfo(index)

        if name then
            local lastOnline
            if not isOnline and type(GetGuildRosterLastOnline) == 'function' then
                local values = Pack(pcall(GetGuildRosterLastOnline, index))
                if values[1] then
                    local n = values.n - 1
                    local first = values[2]
                    if n == 1 and not (type(issecretvalue) == 'function' and issecretvalue(first)) and type(first) == 'number' and first == 0 then
                        values = {n = 5, true, 0, 0, 0, 0}
                        n = 4
                    end
                    local valid = n == 4
                    for i = 2, 5 do
                        local value = values[i]
                        if (type(issecretvalue) == 'function' and issecretvalue(value)) or type(value) ~= 'number' or value < 0 or math.floor(value) ~= value then valid = false; break end
                    end
                    if valid then lastOnline = {years = values[2], months = values[3], days = values[4], hours = values[5]} end
                end
            end
            local parsedRank = tonumber(rankIndex)
            if parsedRank ~= nil and not isValidRankIndex(parsedRank) then
                parsedRank = nil
            end
            local safePublicNote = isAccessibleString(publicNote) and publicNote or ""
            local canOfficer = type(CanViewOfficerNote) == 'function' and CanViewOfficerNote() == true
            local safeOfficerNote = (canOfficer and isAccessibleString(officerNote)) and officerNote or nil
            local parsedLevel = tonumber(level) or 0
            checkLevel60Transition(currentGuildName, name, parsedLevel, classFileName)
            rosterData[#rosterData + 1] = {
                name = name,
                nameLower = utf8Lower(name),
                rank = rankName,
                rankLower = utf8Lower(rankName or ""),
                rankIndex = parsedRank,
                level = parsedLevel,
                class = className or classFileName,
                classFile = classFileName,
                zone = zone,
                zoneLower = utf8Lower(zone or ""),
                publicNote = safePublicNote,
                publicNoteLower = utf8Lower(safePublicNote),
                officerNote = safeOfficerNote,
                isOnline = isOnline == true,
                lastOnline = lastOnline,
            }
        else
            completeScan = false
        end
    end

    local comm = OldKraken.Communication
    scanTotal = total
    scanComplete = completeScan and (#rosterData == total) and total > 0
    statsDirty = true
    if comm and type(comm.PruneRosterPresence) == 'function' and scanComplete then
        comm:PruneRosterPresence(rosterData)
    end

    self:Render()
    handleRankRosterUpdate()
    handleMassRankRosterUpdate()
    if massRankPanel then
        massRankPanel.altLookupCache = nil
        massRankPanel.lastVisibleFirst = nil
        if massRankPanel:IsShown() and massRankState.phase ~= 'waiting' then
            renderMassRankPanel()
        end
    end
    if t0 and OldKraken.PerfRecord then OldKraken:PerfRecord('roster.load', debugprofilestop() - t0) end
    return #rosterData
end

function Roster:RequestUpdate()
    if not IsInGuild or not IsInGuild() then
        chatInfo(T("|cff2ec4b6Old Kraken|r: персонаж не перебуває в гільдії."))
        return
    end

    if OldKraken.Communication.RequestRosterPresence then OldKraken.Communication:RequestRosterPresence() end
    if C_GuildInfo and C_GuildInfo.GuildRoster then
        C_GuildInfo.GuildRoster()
    elseif GuildRoster then
        GuildRoster()
    else
        chatError(T("|cff2ec4b6Old Kraken|r: API оновлення ростера недоступний."))
    end
end

function Roster:ShowList()
    if type(CloseMemberProfile) == "function" then
        CloseMemberProfile()
    end
    self:Show()
end

function Roster:ShowListReadOnly()
    if not GetSettings() then
        chatError(T("|cff2ec4b6Old Kraken|r: база даних ще не ініціалізована."))
        return
    end
    if type(CloseMemberProfile) == "function" then
        CloseMemberProfile()
    end
    if OldKraken.UIHub then
        OldKraken.UIHub:ShowPage("roster")
    else
        local frame = CreateRosterWindow()
        frame:Show()
    end
    if rosterFrame and type(rosterFrame.showRosterTab) == "function" then
        rosterFrame.showRosterTab()
    end
    if #rosterData > 0 and rosterFrame and type(self.Render) == "function" then
        self:Render()
    end
end

function Roster:ShowStats()
    if not GetSettings() then
        chatError(T("|cff2ec4b6Old Kraken|r: база даних ще не ініціалізована."))
        return
    end
    if OldKraken.UIHub then
        OldKraken.UIHub:ShowPage("roster")
    else
        local frame = CreateRosterWindow()
        frame:Show()
    end
    if rosterFrame and type(rosterFrame.showStatsTab) == "function" then
        rosterFrame.showStatsTab()
    end
end

function Roster:ShowHistoryReadOnly()
    if not GetSettings() then
        chatError(T("|cff2ec4b6Old Kraken|r: база даних ще не ініціалізована."))
        return
    end
    if OldKraken.UIHub then
        OldKraken.UIHub:ShowPage("roster")
    else
        local frame = CreateRosterWindow()
        frame:Show()
    end
    if rosterFrame and type(rosterFrame.showHistoryTab) == "function" then
        rosterFrame.showHistoryTab(true)
    end
end

function Roster:Show()
    if not GetSettings() then
        chatError(T("|cff2ec4b6Old Kraken|r: база даних ще не ініціалізована."))
        return
    end

    if OldKraken.UIHub then
        OldKraken.UIHub:ShowPage("roster")
    else
        local frame = CreateRosterWindow()
        frame:Show()
    end
    self:Load()
    self:RequestUpdate()
end

function Roster:Toggle()
    if OldKraken.UIHub and OldKraken.UIHub.frame and OldKraken.UIHub.frame:IsShown()
        and OldKraken.UIHub.currentPage == "roster" then
        OldKraken.UIHub.frame:Hide()
    elseif rosterFrame and rosterFrame:IsShown() and not OldKraken.UIHub then
        rosterFrame:Hide()
    else
        self:Show()
    end
end

if OldKraken.UIHub then
    OldKraken.UIHub:RegisterPage("roster", "Ростер", "01", function(parent)
        return CreateRosterWindow(parent)
    end)
end

local function isFrameVisible(f)
    if type(f) ~= 'table' then return false end
    local shown = type(f.IsShown) == 'function' and f:IsShown()
    if not shown then return false end
    if type(f.IsVisible) == 'function' then
        local vis = f:IsVisible()
        if type(vis) == 'boolean' then return vis end
    end
    return true
end
local eventFrame = CreateFrame("Frame")
eventFrame:RegisterEvent("GUILD_ROSTER_UPDATE")
if type(eventFrame.Hide) == 'function' then eventFrame:Hide() end
function Roster:ScheduleRefresh(reload)
    pendingLoad = pendingLoad or reload == true
    pendingRender = true
    if (isFrameVisible(rosterFrame) or isFrameVisible(rankDialog) or isFrameVisible(massRankPanel)) and type(eventFrame.Show) == 'function' then eventFrame:Show() end
end
eventFrame:SetScript('OnUpdate', function(_, elapsed)
    if not pendingRender then
        refreshElapsed = 0
        if type(eventFrame.Hide) == 'function' then eventFrame:Hide() end
        return
    end
    refreshElapsed = refreshElapsed + elapsed
    if refreshElapsed < 0.15 then return end
    refreshElapsed = 0
    if not isFrameVisible(rosterFrame) and not isFrameVisible(rankDialog) and not isFrameVisible(massRankPanel) then
        if type(eventFrame.Hide) == 'function' then eventFrame:Hide() end
        return
    end
    local reload = pendingLoad
    pendingLoad, pendingRender = false, false
    if type(eventFrame.Hide) == 'function' then eventFrame:Hide() end
    if reload then Roster:Load() else Roster:Render() end
end)
eventFrame:SetScript('OnEvent', function() Roster:ScheduleRefresh(true) end)
if type(OldKraken.On)=='function' then
    OldKraken:On('ROSTER_ADDON_CHANGED',function() Roster:ScheduleRefresh(false) end)
    OldKraken:On('WORKSHOP_PROFESSIONS_CHANGED',function() Roster:ScheduleRefresh(false) end)
    OldKraken:On('GUILD_ROSTER_ALTS_UPDATED',function()
        if massRankPanel then
            massRankPanel.altLookupCache = nil
            massRankPanel.lastVisibleFirst = nil
            if massRankPanel.visibleCache then
                for _, entry in ipairs(massRankPanel.visibleCache) do
                    entry.altMetaResolved = false
                end
            end
            if massRankPanel:IsShown() and massRankState.phase ~= 'waiting' then
                renderMassRankPanel()
            end
        end
        if rosterFrame and rosterFrame.profilePanel and rosterFrame.profilePanel.IsVisible and rosterFrame.profilePanel:IsVisible() and rosterFrame.profilePanel.member then
            RenderMemberProfile(rosterFrame.profilePanel.member)
        end
    end)
end

SLASH_OLDKRAKEN1 = "/okr"
SLASH_OLDKRAKEN2 = "/oldkraken"
SlashCmdList["OLDKRAKEN"] = function(message)
    local command = string.lower(message or "")

    if OldKraken.Communication and OldKraken.Communication:HandleCommand(command) then
        return
    end

    if OldKraken.GroupFinderAPI and OldKraken.GroupFinderAPI:HandleCommand(command) then
        return
    end

    if OldKraken.HandlePerfCommand and OldKraken:HandlePerfCommand(command) then
        return
    end

    if OldKraken.HandleHolidayCommand and OldKraken:HandleHolidayCommand(command) then
        return
    end

    if OldKraken.GuildPulse and OldKraken.GuildPulse.HandleCommand and OldKraken.GuildPulse:HandleCommand(command) then
        return
    end

    if command == 'recipes' then
        if OldKraken.WorkshopRecipes then OldKraken.WorkshopRecipes:Show() end
        return
    elseif command == 'orders' then
        if OldKraken.WorkshopOrders then OldKraken.WorkshopOrders:Show() end
        return
    elseif command == 'workshop' or command == 'craft' then
        if OldKraken.Workshop then OldKraken.Workshop:Show() end
        return
    elseif command == 'rot' or command == 'rotation' then
        if OldKraken.GuildStatics and type(OldKraken.GuildStatics.OpenRotation) == 'function' then
            OldKraken.GuildStatics:OpenRotation()
        end
        return
    elseif command == 'cd' or command == 'cooldowns' then
        if OldKraken.RaidCooldowns then OldKraken.RaidCooldowns:Toggle() end
        return
    elseif command == 'cd test' then
        if OldKraken.RaidCooldowns then OldKraken.RaidCooldowns:ShowSample() end
        return
    elseif command == 'cd test20' or command == 'cd test 20' then
        if OldKraken.RaidCooldowns then OldKraken.RaidCooldowns:ShowSample('20') end
        return
    elseif command == 'cd reset' then
        if OldKraken.RaidCooldowns then OldKraken.RaidCooldowns:Reset() end
        return
    elseif command == 'cd layout' or command == 'cd mode' then
        if OldKraken.RaidCooldowns then
            local mode = OldKraken.RaidCooldowns:ToggleLayout()
            chatInfo(mode == 'columns' and T('Кулдауни рейду: 3 колонки (Варіант Б).') or T('Кулдауни рейду: компактні іконки (Варіант А).'))
        end
        return
    elseif command:match('^cd scale%s+[%d%.]+$') then
        local val = tonumber(command:match('^cd scale%s+([%d%.]+)$'))
        if OldKraken.RaidCooldowns and val then
            local applied = OldKraken.RaidCooldowns:SetScale(val)
            chatInfo(string.format(T('Кулдауни рейду: масштаб %d%%.'), math.floor(applied * 100 + 0.5)))
        end
        return
    elseif command == 'new' or command == 'whatsnew' then
        if OldKraken.WhatsNew then OldKraken.WhatsNew:Show(true) end
        return
    elseif command == 'chat clear' then
        if OldKraken.GuildChat and OldKraken.GuildChat:ClearHistory() then
            chatInfo(T('Історію гільдійського чату очищено.'))
        end
        return
    elseif command == 'chat' then
        if OldKraken.GuildChat then OldKraken.GuildChat:Show() end
        return
    elseif command == 'roster history' then
        if OldKraken.GuildRosterHistory then OldKraken.GuildRosterHistory:Show() end
        return
    elseif command == 'events' or command == 'calendar' then
        if OldKraken.GuildEvents then OldKraken.GuildEvents:Show() end
        return
    elseif command == 'statics' or command == 'static' then
        if OldKraken.GuildStatics then OldKraken.GuildStatics:Show() end
        return
    elseif command == 'alerts group' or command == 'alerts request' or command == 'alerts event' or command == 'alerts workshop' then
        if OldKraken.GroupFinder and OldKraken.GroupFinder.PreviewAlert then
            OldKraken.GroupFinder:PreviewAlert(command == 'alerts group' and 'group' or (command == 'alerts event' and 'event' or (command == 'alerts workshop' and 'workshop' or 'request')))
        end
        return
    elseif command == 'group status' then
        if OldKraken.GroupFinder then OldKraken.GroupFinder:PrintSyncStatus() end
        return
    elseif command == 'group sync' then
        if OldKraken.GroupFinder then OldKraken.GroupFinder:RequestSyncNow() end
        return
    elseif command == 'group' or command == 'groups' then
        if OldKraken.GroupFinder then OldKraken.GroupFinder:Show() end
        return
    end

    if command == "refresh" then
        Roster:RequestUpdate()
    else
        Roster:Show()
    end
end

if OldKraken.LocalizeTable then
    OldKraken.LocalizeTable(STATUS_LABELS)
    OldKraken.LocalizeTable(ADDON_LABELS)
    OldKraken.LocalizeTable(SORT_LABELS)
end
