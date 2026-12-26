-- Lightweight passive raid cooldown tracker for WoW Forever 1.60.1.
-- Uses UNIT_SPELLCAST_SUCCEEDED + C_Spell.GetSpellInfo (legacy CLEU API is nil on Forever).
-- Layout: compact ready-count icon strip on top + active cooldown bars underneath (scales cleanly to 40-man).
-- Lightweight RCD/RCDK sync over PARTY/RAID via Communication.lua (no GUILD broadcast, no external libraries, no XML layout).

local RC = {}
OldKraken.RaidCooldowns = RC

local T = OldKraken.Translate or function(text) return text end

local FALLBACK_ICON = 'Interface\\Icons\\INV_Misc_QuestionMark'
local TICK_INTERVAL = 0.25
local MAX_BARS = 14
local BAR_H = 22
local ICON_CELL = 32
local ICON_SIZE = 24
local ICONS_PER_ROW = 6
local PANEL_W = 224
local COL_W = 178
local COL_GAP = 6
local MAX_COL_ROWS = 14

local CATEGORIES = {
    { key = 'saves', label = 'Сейви' },
    { key = 'heal',  label = 'Хіл / Мана' },
    { key = 'util',  label = 'БР / Утиліті' },
}

-- Canonical Classic/Forever raid cooldowns.
-- Matching supports both base spellID and localized spell name (all ranks).
local SPELL_DEFS = {
    { key = 'rebirth',           id = 20484, class = 'DRUID',   cd = 1800, label = 'Rebirth',                cat = 'util'  },
    { key = 'innervate',         id = 29166, class = 'DRUID',   cd = 360,  label = 'Innervate',              cat = 'heal'  },
    { key = 'tranquility',       id = 740,   class = 'DRUID',   cd = 300,  label = 'Tranquility',            cat = 'heal'  },
    { key = 'shield_wall',       id = 871,   class = 'WARRIOR', cd = 1800, label = 'Shield Wall',            cat = 'saves' },
    { key = 'last_stand',        id = 12975, class = 'WARRIOR', cd = 480,  label = 'Last Stand',             cat = 'saves', talentTree = 3, talentMin = 11 },
    { key = 'challenging_shout', id = 1161,  class = 'WARRIOR', cd = 600,  label = 'Challenging Shout',      cat = 'saves' },
    { key = 'lay_on_hands',      id = 633,   class = 'PALADIN', cd = 3600, label = 'Lay on Hands',           cat = 'heal'  },
    { key = 'divine_shield',     id = 642,   class = 'PALADIN', cd = 300,  label = 'Divine Shield',          cat = 'saves' },
    { key = 'bop',               id = 1022,  class = 'PALADIN', cd = 300,  label = 'Blessing of Protection', cat = 'saves' },
    { key = 'divine_interv',     id = 19752, class = 'PALADIN', cd = 3600, label = 'Divine Intervention',    cat = 'util'  },
    { key = 'mana_tide',         id = 16190, class = 'SHAMAN',  cd = 300,  label = 'Mana Tide Totem',        cat = 'heal',  talentTree = 3, talentMin = 16 },
    { key = 'power_infusion',    id = 10060, class = 'PRIEST',  cd = 180,  label = 'Power Infusion',         cat = 'heal',  talentTree = 1, talentMin = 31 },
    { key = 'soulstone',         id = 20707, class = 'WARLOCK', cd = 1800, label = 'Soulstone',              cat = 'util'  },
}

local defById = {}
local defByKey = {}
local defByName = {}
local spellMetaCache = {}
local nameCacheBuilt = false

for _, def in ipairs(SPELL_DEFS) do
    defById[def.id] = def
    defByKey[def.key] = def
end

local function isSecret(value)
    if type(issecretvalue) == 'function' then
        local ok, secret = pcall(issecretvalue, value)
        if not ok or secret then return true end
    end
    if type(canaccessvalue) == 'function' then
        local ok, accessible = pcall(canaccessvalue, value)
        if not ok or not accessible then return true end
    end
    return false
end

local function fetchSpellInfo(spellId)
    if isSecret(spellId) or type(spellId) ~= 'number' then return nil, nil end
    local cached = spellMetaCache[spellId]
    if cached ~= nil then
        if cached == false then return nil, nil end
        return cached.name, cached.icon
    end
    local name, icon
    if C_Spell and type(C_Spell.GetSpellInfo) == 'function' then
        local ok, info = pcall(C_Spell.GetSpellInfo, spellId)
        if ok and not isSecret(info) and type(info) == 'table' then
            local infoName = info.name
            if not isSecret(infoName) then name = infoName end
            local iconPrimary = info.iconID
            if not isSecret(iconPrimary) and iconPrimary ~= nil then
                icon = iconPrimary
            else
                local iconFallback = info.originalIconID
                if not isSecret(iconFallback) and iconFallback ~= nil then
                    icon = iconFallback
                end
            end
        end
    end
    if type(name) == 'string' and name ~= '' then
        spellMetaCache[spellId] = { name = name, icon = icon or FALLBACK_ICON }
        return name, icon or FALLBACK_ICON
    end
    spellMetaCache[spellId] = false
    return nil, nil
end

local function ensureNameIndex()
    if nameCacheBuilt then return end
    if not (C_Spell and type(C_Spell.GetSpellInfo) == 'function') then return end
    nameCacheBuilt = true
    for _, def in ipairs(SPELL_DEFS) do
        local name = fetchSpellInfo(def.id)
        if type(name) == 'string' and name ~= '' then
            defByName[name] = def
        end
    end
end

local function matchSpellDef(spellId)
    if isSecret(spellId) or type(spellId) ~= 'number' then return nil end
    local direct = defById[spellId]
    if direct then return direct end
    ensureNameIndex()
    local name = fetchSpellInfo(spellId)
    if type(name) == 'string' and name ~= '' then
        return defByName[name]
    end
    return nil
end

local function nowClock()
    if type(GetTime) == 'function' then return GetTime() end
    return 0
end

local function classColor(classFile)
    local colors = OldKraken.UIStyle and OldKraken.UIStyle.Colors
    local cc = (colors and colors.classes) or RAID_CLASS_COLORS
    local c = (cc and classFile and cc[classFile]) or nil
    if c then return c.r or c[1] or 0.85, c.g or c[2] or 0.85, c.b or c[3] or 0.85 end
    return 0.88, 0.90, 0.94
end

local function formatRemaining(sec)
    if sec <= 0 then return T('Готово') end
    local s = math.ceil(sec)
    local m = math.floor(s / 60)
    return string.format('%d:%02d', m, s % 60)
end

-- State
local activeTimers = {} -- ["playerName:spellKey"] = { name, classFile, spellKey, expiresAt, cd, icon, spellName }
local rosterByKey = {}  -- ["playerName:spellKey"] = { name, classFile, spellKey, cd, icon, spellName }
local confirmedTalentKeys = {} -- ["playerName:spellKey"] = true once cast is observed in session
local exactKnownTalentsByName = {} -- [playerName] = { [spellKey] = true } exact ground truth from RCDK
local lastKnownSpecPointsByName = {} -- [playerName] = "t1/t2/t3" for respec invalidation
local lastSentBySpell = {} -- [spellKey] = GetTime() for 1s broadcast dedup
local lastRemoteByKey = {} -- ["playerName:spellKey"] = GetTime() for 2s inbound semantic dedup
local lastKnownPayloadSent = nil
local lastKnownBroadcastAt = 0
local widget = nil
local filterPopup = nil
local filterRows = {}
local iconCells = {}
local barRows = {}
local colHeaders = {}
local colRows = {}
local eventFrame = nil
local selfCastFrame = nil
local updateElapsed = 0

local function clampScale(val)
    local n = tonumber(val) or 1
    if n < 0.75 then n = 0.75 end
    if n > 1.35 then n = 1.35 end
    return math.floor(n * 20 + 0.5) / 20
end

local function getSettings()
    local db = OldKraken.DB
    if not db or type(db.settings) ~= 'table' then return nil end
    if type(db.settings.raidCooldowns) ~= 'table' then
        db.settings.raidCooldowns = {
            enabled = false,
            locked = false,
            layout = 'compact',
            scale = 1,
            x = -260,
            y = -180,
            point = 'TOPRIGHT',
        }
    end
    if db.settings.raidCooldowns.layout ~= 'columns' then
        db.settings.raidCooldowns.layout = 'compact'
    end
    if type(db.settings.raidCooldowns.disabled) ~= 'table' then
        db.settings.raidCooldowns.disabled = {}
    end
    db.settings.raidCooldowns.scale = clampScale(db.settings.raidCooldowns.scale)
    return db.settings.raidCooldowns
end

local function refreshFilterPopup()
    if not filterPopup then return end
    local cfg = getSettings()
    local isCols = cfg and cfg.layout == 'columns'
    if filterPopup.compactBtn and filterPopup.compactBtn.bg and filterPopup.compactBtn.label then
        if isCols then
            filterPopup.compactBtn.bg:SetColorTexture(0.09, 0.12, 0.18, 0.90)
            filterPopup.compactBtn.label:SetTextColor(0.72, 0.78, 0.88)
        else
            filterPopup.compactBtn.bg:SetColorTexture(0.20, 0.31, 0.56, 0.95)
            filterPopup.compactBtn.label:SetTextColor(0.95, 0.97, 1.0)
        end
    end
    if filterPopup.colsBtn and filterPopup.colsBtn.bg and filterPopup.colsBtn.label then
        if isCols then
            filterPopup.colsBtn.bg:SetColorTexture(0.20, 0.31, 0.56, 0.95)
            filterPopup.colsBtn.label:SetTextColor(0.95, 0.97, 1.0)
        else
            filterPopup.colsBtn.bg:SetColorTexture(0.09, 0.12, 0.18, 0.90)
            filterPopup.colsBtn.label:SetTextColor(0.72, 0.78, 0.88)
        end
    end
    for i = 1, #filterRows do
        local row = filterRows[i]
        local on = RC:IsSpellTracked(row.spellKey)
        if row.checkFill then row.checkFill:SetShown(on) end
        if row.icon then row.icon:SetAlpha(on and 1 or 0.45) end
        if row.nameLbl then row.nameLbl:SetAlpha(on and 1 or 0.60) end
    end
end

local function createFilterPopup()
    if filterPopup then return filterPopup end
    if type(CreateFrame) ~= 'function' then return nil end
    local UIStyle = OldKraken.UIStyle
    local c = (UIStyle and UIStyle.Colors) or {}
    local popW = 216
    local p = CreateFrame('Frame', nil, UIParent, 'BackdropTemplate')
    p:SetSize(popW, 300)
    p:SetFrameStrata('DIALOG')
    p:SetMovable(true)
    p:EnableMouse(true)
    if p.SetClampedToScreen then p:SetClampedToScreen(true) end
    p:RegisterForDrag('LeftButton')
    p:SetScript('OnDragStart', function(self) self:StartMoving() end)
    p:SetScript('OnDragStop', function(self) self:StopMovingOrSizing() end)
    if p.SetBackdrop then
        p:SetBackdrop({
            bgFile = 'Interface\\Buttons\\WHITE8X8',
            edgeFile = 'Interface\\Buttons\\WHITE8X8',
            edgeSize = 1,
        })
        p:SetBackdropColor(0.035, 0.048, 0.072, 0.86)
        local edge = c.panelEdge or { 0.16, 0.21, 0.29, 1 }
        p:SetBackdropBorderColor(edge[1], edge[2], edge[3], 0.80)
    end

    local hdr = p:CreateFontString(nil, 'OVERLAY', 'GameFontNormalSmall')
    hdr:SetPoint('TOPLEFT', p, 'TOPLEFT', 10, -8)
    if UIStyle and UIStyle.Font then UIStyle.Font(hdr, 11, true) end
    local gold = c.brandGold or { 0.88, 0.69, 0.32 }
    hdr:SetTextColor(gold[1], gold[2], gold[3])
    hdr:SetText(T('Фільтр КД'))

    local closeBtn = CreateFrame('Button', nil, p)
    closeBtn:SetSize(18, 18)
    closeBtn:SetPoint('TOPRIGHT', p, 'TOPRIGHT', -5, -4)
    local closeTxt = closeBtn:CreateFontString(nil, 'OVERLAY', 'GameFontNormal')
    closeTxt:SetAllPoints(closeBtn)
    if UIStyle and UIStyle.Font then UIStyle.Font(closeTxt, 14, true) end
    closeTxt:SetText('×')
    closeTxt:SetTextColor(0.76, 0.82, 0.90)
    closeBtn:SetScript('OnClick', function() RC:HideFilter() end)
    closeBtn:SetScript('OnEnter', function() closeTxt:SetTextColor(1, 1, 1) end)
    closeBtn:SetScript('OnLeave', function() closeTxt:SetTextColor(0.76, 0.82, 0.90) end)

    -- Clear layout mode selector inside popup (replaces cryptic 1C/3C header button)
    local function makeModeBtn(label, xOff, targetLayout)
        local btn = CreateFrame('Button', nil, p)
        btn:SetSize(94, 20)
        btn:SetPoint('TOPLEFT', p, 'TOPLEFT', xOff, -28)
        local bg = btn:CreateTexture(nil, 'BACKGROUND')
        bg:SetAllPoints(btn)
        bg:SetColorTexture(0.09, 0.12, 0.18, 0.90)
        btn.bg = bg
        local txt = btn:CreateFontString(nil, 'OVERLAY', 'GameFontNormalSmall')
        txt:SetAllPoints(btn)
        if UIStyle and UIStyle.Font then UIStyle.Font(txt, 10, true) end
        txt:SetText(label)
        btn.label = txt
        btn:SetScript('OnClick', function()
            local cfg = getSettings()
            if cfg then cfg.layout = targetLayout end
            refreshFilterPopup()
            if widget and widget:IsShown() then RC:RefreshUI() end
        end)
        return btn
    end
    p.compactBtn = makeModeBtn(T('Іконки'), 10, 'compact')
    p.colsBtn = makeModeBtn(T('3 колонки'), 112, 'columns')

    local y = -56
    filterRows = {}
    for _, cat in ipairs(CATEGORIES) do
        local catLbl = p:CreateFontString(nil, 'OVERLAY', 'GameFontNormalSmall')
        catLbl:SetPoint('TOPLEFT', p, 'TOPLEFT', 10, y)
        if UIStyle and UIStyle.Font then UIStyle.Font(catLbl, 10, true) end
        catLbl:SetTextColor(0.68, 0.76, 0.88)
        catLbl:SetText(T(cat.label))
        y = y - 16
        for _, def in ipairs(SPELL_DEFS) do
            if def.cat == cat.key then
                local row = CreateFrame('Button', nil, p)
                row:SetSize(popW - 20, 19)
                row:SetPoint('TOPLEFT', p, 'TOPLEFT', 10, y)
                local box = row:CreateTexture(nil, 'BORDER')
                box:SetSize(12, 12)
                box:SetPoint('LEFT', row, 'LEFT', 0, 0)
                box:SetColorTexture(0.26, 0.33, 0.44, 0.95)
                local boxIn = row:CreateTexture(nil, 'ARTWORK')
                boxIn:SetSize(10, 10)
                boxIn:SetPoint('CENTER', box, 'CENTER', 0, 0)
                boxIn:SetColorTexture(0.05, 0.07, 0.11, 1)
                local checkFill = row:CreateTexture(nil, 'OVERLAY')
                checkFill:SetSize(6, 6)
                checkFill:SetPoint('CENTER', box, 'CENTER', 0, 0)
                checkFill:SetColorTexture(0.41, 0.86, 0.55, 1)
                row.checkFill = checkFill

                local sName, sIcon = fetchSpellInfo(def.id)
                local icon = row:CreateTexture(nil, 'ARTWORK')
                icon:SetSize(15, 15)
                icon:SetPoint('LEFT', box, 'RIGHT', 6, 0)
                icon:SetTexture(sIcon or FALLBACK_ICON)
                row.icon = icon

                local r, g, b = classColor(def.class)
                local nameLbl = row:CreateFontString(nil, 'OVERLAY', 'GameFontHighlightSmall')
                nameLbl:SetPoint('LEFT', icon, 'RIGHT', 6, 0)
                nameLbl:SetPoint('RIGHT', row, 'RIGHT', 0, 0)
                nameLbl:SetJustifyH('LEFT')
                nameLbl:SetWordWrap(false)
                if UIStyle and UIStyle.Font then UIStyle.Font(nameLbl, 10, false) end
                nameLbl:SetTextColor(r, g, b)
                nameLbl:SetText(sName or def.label or def.key)
                row.nameLbl = nameLbl
                row.spellKey = def.key

                row:SetScript('OnClick', function()
                    RC:SetSpellTracked(def.key, not RC:IsSpellTracked(def.key))
                end)
                filterRows[#filterRows + 1] = row
                y = y - 20
            end
        end
        y = y - 6
    end

    local function makeFooterBtn(label, xOff, enableAll)
        local btn = CreateFrame('Button', nil, p)
        btn:SetSize(94, 20)
        btn:SetPoint('TOPLEFT', p, 'TOPLEFT', xOff, y - 2)
        local bg = btn:CreateTexture(nil, 'BACKGROUND')
        bg:SetAllPoints(btn)
        bg:SetColorTexture(0.11, 0.16, 0.24, 0.95)
        local txt = btn:CreateFontString(nil, 'OVERLAY', 'GameFontNormalSmall')
        txt:SetAllPoints(btn)
        if UIStyle and UIStyle.Font then UIStyle.Font(txt, 10, true) end
        txt:SetTextColor(0.84, 0.89, 0.96)
        txt:SetText(label)
        btn:SetScript('OnClick', function() RC:SetAllSpellsTracked(enableAll) end)
        return btn
    end
    makeFooterBtn(T('Усі'), 10, true)
    makeFooterBtn(T('Жодного'), 112, false)

    p:SetHeight(math.abs(y) + 32)
    p:Hide()
    filterPopup = p
    refreshFilterPopup()
    return p
end

function RC:ShowFilter()
    local p = createFilterPopup()
    if not p then return false end
    p:ClearAllPoints()
    if widget and widget:IsShown() then
        local openLeft = false
        if type(widget.GetRight) == 'function' and UIParent and type(UIParent.GetRight) == 'function' then
            local wr, pr = widget:GetRight(), UIParent:GetRight()
            if wr and pr and (pr - wr) < 224 then openLeft = true end
        end
        if openLeft then
            p:SetPoint('TOPRIGHT', widget, 'TOPLEFT', -6, 0)
        else
            p:SetPoint('TOPLEFT', widget, 'TOPRIGHT', 6, 0)
        end
    else
        p:SetPoint('CENTER', UIParent, 'CENTER', 0, 0)
    end
    refreshFilterPopup()
    p:Show()
    return true
end

function RC:HideFilter()
    if filterPopup then filterPopup:Hide() end
    return true
end

function RC:ToggleFilter()
    if filterPopup and filterPopup:IsShown() then
        return self:HideFilter()
    end
    return self:ShowFilter()
end

function RC:IsSpellTracked(spellKey)
    if type(spellKey) ~= 'string' or spellKey == '' then return false end
    local cfg = getSettings()
    if not cfg or type(cfg.disabled) ~= 'table' then return true end
    return cfg.disabled[spellKey] ~= true
end

function RC:SetSpellTracked(spellKey, enabled)
    if not defByKey[spellKey] then return false end
    local cfg = getSettings()
    if not cfg then return false end
    if enabled == false then
        cfg.disabled[spellKey] = true
    else
        cfg.disabled[spellKey] = nil
    end
    refreshFilterPopup()
    if widget and widget:IsShown() then
        self:RefreshUI()
    end
    return true
end

function RC:SetAllSpellsTracked(enabled)
    local cfg = getSettings()
    if not cfg then return false end
    if enabled == false then
        for _, def in ipairs(SPELL_DEFS) do
            cfg.disabled[def.key] = true
        end
    else
        cfg.disabled = {}
    end
    refreshFilterPopup()
    if widget and widget:IsShown() then
        self:RefreshUI()
    end
    return true
end

local function updateHeaderButtons()
    if not widget then return end
    local cfg = getSettings()
    local isLocked = cfg and cfg.locked == true
    if widget.lockBtn and widget.lockBtn.label then
        widget.lockBtn.label:SetText(isLocked and T('Lock') or T('Free'))
        if isLocked then
            widget.lockBtn.label:SetTextColor(1.0, 0.72, 0.35)
        else
            widget.lockBtn.label:SetTextColor(0.70, 0.76, 0.84)
        end
    end
    refreshFilterPopup()
end

local function buildSnapshot(now)
    -- Clean expired timers first
    local activeList = {}
    local activeKeys = {}
    for k, entry in pairs(activeTimers) do
        if entry.expiresAt > now then
            activeKeys[k] = true
            if RC:IsSpellTracked(entry.spellKey) then
                activeList[#activeList + 1] = {
                    key = k,
                    name = entry.name,
                    classFile = entry.classFile,
                    spellKey = entry.spellKey,
                    icon = entry.icon or FALLBACK_ICON,
                    spellName = entry.spellName or entry.spellKey,
                    rem = entry.expiresAt - now,
                    cd = entry.cd or 1,
                }
            end
        else
            activeTimers[k] = nil
        end
    end
    table.sort(activeList, function(a, b)
        if a.rem ~= b.rem then return a.rem < b.rem end
        if a.spellName ~= b.spellName then return a.spellName < b.spellName end
        return a.name < b.name
    end)

    -- Aggregate per-spell ready/active counts for the top icon strip
    local bySpell = {}
    for _, def in ipairs(SPELL_DEFS) do
        if RC:IsSpellTracked(def.key) then
            local sName, sIcon = fetchSpellInfo(def.id)
            bySpell[def.key] = {
                def = def,
                spellName = sName or def.label or def.key,
                icon = sIcon or FALLBACK_ICON,
                ready = {},
                onCd = {},
            }
        end
    end
    for k, entry in pairs(rosterByKey) do
        local bucket = bySpell[entry.spellKey]
        if bucket then
            if activeKeys[k] then
                bucket.onCd[#bucket.onCd + 1] = {
                    name = entry.name,
                    classFile = entry.classFile,
                    rem = activeTimers[k].expiresAt - now,
                }
            else
                bucket.ready[#bucket.ready + 1] = {
                    name = entry.name,
                    classFile = entry.classFile,
                }
            end
        end
    end
    -- Include active casts from players not in rosterByKey
    for _, item in ipairs(activeList) do
        if not rosterByKey[item.key] then
            local bucket = bySpell[item.spellKey]
            if bucket then
                bucket.onCd[#bucket.onCd + 1] = {
                    name = item.name,
                    classFile = item.classFile,
                    rem = item.rem,
                }
            end
        end
    end

    local iconList = {}
    for _, def in ipairs(SPELL_DEFS) do
        local bucket = bySpell[def.key]
        if bucket and (#bucket.ready > 0 or #bucket.onCd > 0) then
            table.sort(bucket.ready, function(a, b) return a.name < b.name end)
            table.sort(bucket.onCd, function(a, b) return a.rem < b.rem end)
            iconList[#iconList + 1] = bucket
        end
    end

    return iconList, activeList
end

local function ensureUpdateScript()
    if not widget then return end
    if widget:IsShown() and next(activeTimers) ~= nil then
        updateElapsed = 0
        widget:SetScript('OnUpdate', function(_, elapsed)
            updateElapsed = updateElapsed + (elapsed or 0)
            if updateElapsed < TICK_INTERVAL then return end
            updateElapsed = 0
            RC:RefreshUI()
        end)
    else
        updateElapsed = 0
        widget:SetScript('OnUpdate', nil)
    end
end

function RC:RefreshUI()
    if not widget or not widget:IsShown() then return end
    local now = nowClock()
    local iconList, activeList = buildSnapshot(now)
    local cfg = getSettings()
    local layout = (cfg and cfg.layout) or 'compact'
    updateHeaderButtons()

    if layout == 'columns' then
        -- Hide compact-only elements
        for i = 1, #iconCells do iconCells[i]:Hide() end
        for i = 1, MAX_BARS do barRows[i]:Hide() end
        if widget.divider then widget.divider:Hide() end

        local totalW = 14 + #CATEGORIES * COL_W + (#CATEGORIES - 1) * COL_GAP
        widget:SetWidth(totalW)

        -- Bucket entries per category (active first, then ready)
        local catLists = {}
        for cIdx = 1, #CATEGORIES do catLists[CATEGORIES[cIdx].key] = {} end
        local seenKeys = {}
        for _, item in ipairs(activeList) do
            local def = defByKey[item.spellKey]
            local catKey = (def and def.cat) or 'util'
            local lst = catLists[catKey]
            lst[#lst + 1] = {
                name = item.name,
                classFile = item.classFile,
                icon = item.icon,
                rem = item.rem,
                cd = item.cd,
                active = true,
            }
            seenKeys[item.key] = true
        end
        local readyAll = {}
        for k, entry in pairs(rosterByKey) do
            if not seenKeys[k] and RC:IsSpellTracked(entry.spellKey) then
                local def = defByKey[entry.spellKey]
                local catKey = (def and def.cat) or 'util'
                readyAll[#readyAll + 1] = {
                    cat = catKey,
                    name = entry.name,
                    classFile = entry.classFile,
                    icon = entry.icon,
                    spellName = entry.spellName or entry.spellKey,
                    rem = 0,
                    cd = entry.cd or 1,
                    active = false,
                }
            end
        end
        table.sort(readyAll, function(a, b)
            if a.spellName ~= b.spellName then return a.spellName < b.spellName end
            return a.name < b.name
        end)
        for _, rItem in ipairs(readyAll) do
            local lst = catLists[rItem.cat]
            lst[#lst + 1] = rItem
        end

        local maxShown = 0
        local visibleCols = 0
        for cIdx, cat in ipairs(CATEGORIES) do
            local hdr = colHeaders[cIdx]
            local lst = catLists[cat.key]
            local rowsForCol = colRows[cIdx]
            if #lst > 0 then
                visibleCols = visibleCols + 1
                local colX = 7 + (visibleCols - 1) * (COL_W + COL_GAP)
                if hdr then
                    hdr:ClearAllPoints()
                    hdr:SetPoint('TOPLEFT', widget, 'TOPLEFT', colX, -26)
                    hdr:SetText(string.format('%s (%d)', T(cat.label), #lst))
                    hdr:Show()
                end
                local shownInCol = math.min(#lst, MAX_COL_ROWS)
                if shownInCol > maxShown then maxShown = shownInCol end
                for rIdx = 1, MAX_COL_ROWS do
                    local row = rowsForCol and rowsForCol[rIdx]
                    local item = lst[rIdx]
                    if row then
                        if item then
                            row:ClearAllPoints()
                            row:SetPoint('TOPLEFT', widget, 'TOPLEFT', colX, -42 - (rIdx - 1) * (BAR_H + 2))
                            row.icon:SetTexture(item.icon or FALLBACK_ICON)
                            local r, g, b = classColor(item.classFile)
                            row.nameLbl:SetText(item.name)
                            row.nameLbl:SetTextColor(r, g, b)
                            row.timeLbl:SetText(formatRemaining(item.rem))
                            if item.active then
                                local frac = math.max(0, math.min(1, item.rem / item.cd))
                                row.bar:SetWidth(math.max(1, math.floor(COL_W * frac)))
                                row.bar:SetColorTexture(r, g, b, 0.42)
                                row.bar:Show()
                                row.timeLbl:SetTextColor(1, 0.85, 0.45)
                            else
                                row.bar:Hide()
                                row.timeLbl:SetTextColor(0.41, 0.86, 0.55)
                            end
                            row:Show()
                        else
                            row:Hide()
                        end
                    end
                end
            else
                if hdr then hdr:Hide() end
                for rIdx = 1, MAX_COL_ROWS do
                    local row = rowsForCol and rowsForCol[rIdx]
                    if row then row:Hide() end
                end
            end
        end

        if visibleCols > 0 then
            local dynW = 14 + visibleCols * COL_W + (visibleCols - 1) * COL_GAP
            widget:SetWidth(math.max(PANEL_W, dynW))
            if widget.emptyLbl then widget.emptyLbl:SetShown(false) end
            widget:SetHeight(42 + math.max(1, maxShown) * (BAR_H + 2) + 8)
        else
            widget:SetWidth(PANEL_W)
            if widget.emptyLbl then
                widget.emptyLbl:ClearAllPoints()
                widget.emptyLbl:SetPoint('TOPLEFT', widget, 'TOPLEFT', 8, -30)
                widget.emptyLbl:SetShown(true)
            end
            widget:SetHeight(56)
        end
        ensureUpdateScript()
        return
    end

    -- Compact layout (Variant A)
    widget:SetWidth(PANEL_W)
    for cIdx = 1, #colHeaders do colHeaders[cIdx]:Hide() end
    for cIdx = 1, #colRows do
        for rIdx = 1, MAX_COL_ROWS do
            if colRows[cIdx][rIdx] then colRows[cIdx][rIdx]:Hide() end
        end
    end

    local iconRows = math.ceil(#iconList / ICONS_PER_ROW)
    local iconsHeight = iconRows > 0 and (iconRows * ICON_CELL + 4) or 0
    local barTop = 26 + iconsHeight + (iconRows > 0 and 4 or 0)
    local shownBars = math.min(#activeList, MAX_BARS)

    for i = 1, #iconCells do
        local cell = iconCells[i]
        local bucket = iconList[i]
        if bucket then
            local col = (i - 1) % ICONS_PER_ROW
            local row = math.floor((i - 1) / ICONS_PER_ROW)
            cell:ClearAllPoints()
            cell:SetPoint('TOPLEFT', widget, 'TOPLEFT', 10 + col * (ICON_CELL + 2), -26 - row * ICON_CELL)
            cell.icon:SetTexture(bucket.icon or FALLBACK_ICON)
            local readyCount = #bucket.ready
            cell.countLbl:SetText(tostring(readyCount))
            if readyCount > 0 then
                cell.icon:SetAlpha(1)
                if cell.icon.SetDesaturated then cell.icon:SetDesaturated(false) end
                cell.countLbl:SetTextColor(0.41, 0.92, 0.55)
            else
                cell.icon:SetAlpha(0.40)
                if cell.icon.SetDesaturated then cell.icon:SetDesaturated(true) end
                cell.countLbl:SetTextColor(1.0, 0.48, 0.43)
            end
            cell.bucket = bucket
            cell:Show()
        else
            cell.bucket = nil
            cell:Hide()
        end
    end

    if widget.divider then
        if iconRows > 0 and shownBars > 0 then
            widget.divider:ClearAllPoints()
            widget.divider:SetPoint('TOPLEFT', widget, 'TOPLEFT', 8, -barTop + 3)
            widget.divider:SetPoint('TOPRIGHT', widget, 'TOPRIGHT', -8, -barTop + 3)
            widget.divider:Show()
        else
            widget.divider:Hide()
        end
    end

    for i = 1, MAX_BARS do
        local row = barRows[i]
        local item = activeList[i]
        if row then
            if item then
                row:ClearAllPoints()
                row:SetPoint('TOPLEFT', widget, 'TOPLEFT', 7, -barTop - (i - 1) * (BAR_H + 2))
                row.icon:SetTexture(item.icon or FALLBACK_ICON)
                local r, g, b = classColor(item.classFile)
                row.nameLbl:SetText(item.name)
                row.nameLbl:SetTextColor(r, g, b)
                row.timeLbl:SetText(formatRemaining(item.rem))
                local frac = math.max(0, math.min(1, item.rem / item.cd))
                row.bar:SetWidth(math.max(1, math.floor((PANEL_W - 14) * frac)))
                row.bar:SetColorTexture(r, g, b, 0.42)
                row.bar:Show()
                row.timeLbl:SetTextColor(1, 0.85, 0.45)
                row:Show()
            else
                row:Hide()
            end
        end
    end

    local hasAnything = (#iconList > 0 or shownBars > 0)
    if widget.emptyLbl then
        widget.emptyLbl:ClearAllPoints()
        widget.emptyLbl:SetPoint('TOPLEFT', widget, 'TOPLEFT', 8, -30)
        widget.emptyLbl:SetShown(not hasAnything)
    end

    local barsHeight = shownBars > 0 and (shownBars * (BAR_H + 2) + 6) or (hasAnything and 6 or 24)
    widget:SetHeight(barTop + barsHeight)

    ensureUpdateScript()
end

local function createWidget()
    if widget then return widget end
    if type(CreateFrame) ~= 'function' then return nil end
    local UIStyle = OldKraken.UIStyle
    local c = (UIStyle and UIStyle.Colors) or {}
    local f = CreateFrame('Frame', nil, UIParent, 'BackdropTemplate')
    f:SetSize(PANEL_W, 60)
    f:SetFrameStrata('HIGH')
    f:SetMovable(true)
    f:EnableMouse(true)
    if f.SetClampedToScreen then f:SetClampedToScreen(true) end
    f:RegisterForDrag('LeftButton')
    f:SetScript('OnDragStart', function(self)
        local cfgNow = getSettings()
        if cfgNow and cfgNow.locked == true then return end
        self:StartMoving()
    end)
    f:SetScript('OnDragStop', function(self)
        self:StopMovingOrSizing()
        local cfg = getSettings()
        if cfg and type(self.GetPoint) == 'function' then
            local pt, _, _, x, y = self:GetPoint()
            if pt then cfg.point, cfg.x, cfg.y = pt, x or 0, y or 0 end
        end
    end)
    if f.SetBackdrop then
        f:SetBackdrop({
            bgFile = 'Interface\\Buttons\\WHITE8X8',
            edgeFile = 'Interface\\Buttons\\WHITE8X8',
            edgeSize = 1,
        })
        f:SetBackdropColor(0.035, 0.048, 0.072, 0.56)
        local edge = c.panelEdge or { 0.16, 0.21, 0.29, 1 }
        f:SetBackdropBorderColor(edge[1], edge[2], edge[3], 0.55)
    end

    local cfg = getSettings()
    if cfg then
        f:SetPoint(cfg.point or 'TOPRIGHT', UIParent, cfg.point or 'TOPRIGHT', cfg.x or -260, cfg.y or -180)
        if f.SetScale then f:SetScale(clampScale(cfg.scale)) end
    else
        f:SetPoint('TOPRIGHT', UIParent, 'TOPRIGHT', -260, -180)
    end
    if f.EnableMouseWheel then f:EnableMouseWheel(true) end
    f:SetScript('OnMouseWheel', function(_, delta)
        if type(IsControlKeyDown) == 'function' and IsControlKeyDown() then
            local cur = RC:GetScale()
            RC:SetScale(cur + (delta > 0 and 0.05 or -0.05))
        end
    end)

    local title = f:CreateFontString(nil, 'OVERLAY', 'GameFontNormalSmall')
    title:SetPoint('TOPLEFT', f, 'TOPLEFT', 8, -7)
    if UIStyle and UIStyle.Font then UIStyle.Font(title, 11, true) end
    local gold = c.brandGold or { 0.88, 0.69, 0.32 }
    title:SetTextColor(gold[1], gold[2], gold[3])
    title:SetText(T('Кулдауни рейду'))

    local closeBtn = CreateFrame('Button', nil, f)
    closeBtn:SetSize(18, 18)
    closeBtn:SetPoint('TOPRIGHT', f, 'TOPRIGHT', -5, -4)
    local closeTxt = closeBtn:CreateFontString(nil, 'OVERLAY', 'GameFontNormal')
    closeTxt:SetAllPoints(closeBtn)
    if UIStyle and UIStyle.Font then UIStyle.Font(closeTxt, 14, true) end
    closeTxt:SetText('×')
    closeTxt:SetTextColor(0.76, 0.82, 0.90)
    closeBtn:SetScript('OnClick', function() RC:Hide() end)
    closeBtn:SetScript('OnEnter', function() closeTxt:SetTextColor(1, 1, 1) end)
    closeBtn:SetScript('OnLeave', function() closeTxt:SetTextColor(0.76, 0.82, 0.90) end)

    local filterBtn = CreateFrame('Button', nil, f)
    filterBtn:SetSize(16, 16)
    filterBtn:SetPoint('RIGHT', closeBtn, 'LEFT', -4, 0)
    local filterIcon = filterBtn:CreateTexture(nil, 'ARTWORK')
    filterIcon:SetSize(13, 13)
    filterIcon:SetPoint('CENTER', filterBtn, 'CENTER', 0, 0)
    local addonName = (OldKraken and OldKraken.name) or 'OldKraken'
    filterIcon:SetTexture('Interface\\AddOns\\' .. addonName .. '\\Media\\IconGear.tga')
    filterIcon:SetAlpha(0.80)
    filterBtn:SetScript('OnClick', function() RC:ToggleFilter() end)
    filterBtn:SetScript('OnEnter', function(self)
        filterIcon:SetAlpha(1.0)
        if not GameTooltip then return end
        GameTooltip:SetOwner(self, 'ANCHOR_TOP')
        GameTooltip:SetText(T('Фільтр КД'))
        GameTooltip:AddLine(T('Вибирає, які саме кулдауни показувати на вашому екрані (ваші касти все одно транслюються рейду).'), 0.78, 0.84, 0.92, true)
        GameTooltip:Show()
    end)
    filterBtn:SetScript('OnLeave', function()
        filterIcon:SetAlpha(0.80)
        if GameTooltip then GameTooltip:Hide() end
    end)
    f.filterBtn = filterBtn

    local lockBtn = CreateFrame('Button', nil, f)
    lockBtn:SetSize(30, 16)
    lockBtn:SetPoint('RIGHT', filterBtn, 'LEFT', -4, 0)
    local lockTxt = lockBtn:CreateFontString(nil, 'OVERLAY', 'GameFontNormalSmall')
    lockTxt:SetAllPoints(lockBtn)
    if UIStyle and UIStyle.Font then UIStyle.Font(lockTxt, 10, true) end
    lockTxt:SetTextColor(0.70, 0.76, 0.84)
    lockBtn.label = lockTxt
    lockBtn:SetScript('OnClick', function() RC:ToggleLock() end)
    lockBtn:SetScript('OnEnter', function(self)
        if not GameTooltip then return end
        GameTooltip:SetOwner(self, 'ANCHOR_TOP')
        GameTooltip:SetText(T('Блокування позиції'))
        GameTooltip:AddLine(T('Блокує або розблоковує перетягування панелі кулдаунів.'), 0.78, 0.84, 0.92, true)
        GameTooltip:Show()
    end)
    lockBtn:SetScript('OnLeave', function() if GameTooltip then GameTooltip:Hide() end end)
    f.lockBtn = lockBtn

    local emptyLbl = f:CreateFontString(nil, 'OVERLAY', 'GameFontHighlightSmall')
    emptyLbl:SetPoint('TOPLEFT', f, 'TOPLEFT', 8, -30)
    emptyLbl:SetTextColor(0.58, 0.65, 0.74)
    emptyLbl:SetText(T('Немає активних КД'))
    f.emptyLbl = emptyLbl

    local divider = f:CreateTexture(nil, 'BORDER')
    divider:SetHeight(1)
    divider:SetColorTexture(0.28, 0.34, 0.44, 0.55)
    divider:Hide()
    f.divider = divider

    -- Ready-count icon strip cells
    for i = 1, #SPELL_DEFS do
        local cell = CreateFrame('Frame', nil, f)
        cell:SetSize(ICON_SIZE, ICON_SIZE)
        cell:EnableMouse(true)

        local icon = cell:CreateTexture(nil, 'ARTWORK')
        icon:SetAllPoints(cell)
        icon:SetTexture(FALLBACK_ICON)
        cell.icon = icon

        local badgeBg = cell:CreateTexture(nil, 'OVERLAY')
        badgeBg:SetSize(14, 13)
        badgeBg:SetPoint('BOTTOMRIGHT', cell, 'BOTTOMRIGHT', 2, -2)
        badgeBg:SetColorTexture(0.02, 0.03, 0.05, 0.85)

        local countLbl = cell:CreateFontString(nil, 'OVERLAY', 'GameFontNormalSmall')
        countLbl:SetPoint('CENTER', badgeBg, 'CENTER', 0, 0)
        if UIStyle and UIStyle.Font then UIStyle.Font(countLbl, 10, true) end
        countLbl:SetText('0')
        cell.countLbl = countLbl

        cell:SetScript('OnEnter', function(self)
            local b = self.bucket
            if not b or not GameTooltip then return end
            GameTooltip:SetOwner(self, 'ANCHOR_LEFT')
            GameTooltip:SetText(b.spellName)
            if #b.ready > 0 then
                GameTooltip:AddLine(T('Готово') .. ':', 0.41, 0.86, 0.55)
                for _, p in ipairs(b.ready) do
                    local r, g, bl = classColor(p.classFile)
                    GameTooltip:AddLine(p.name, r, g, bl)
                end
            end
            if #b.onCd > 0 then
                GameTooltip:AddLine(T('На КД') .. ':', 1.0, 0.72, 0.35)
                for _, p in ipairs(b.onCd) do
                    local r, g, bl = classColor(p.classFile)
                    GameTooltip:AddDoubleLine(p.name, formatRemaining(p.rem), r, g, bl, 1, 0.85, 0.45)
                end
            end
            GameTooltip:Show()
        end)
        cell:SetScript('OnLeave', function() if GameTooltip then GameTooltip:Hide() end end)

        cell:Hide()
        iconCells[i] = cell
    end

    -- Active cooldown bars
    for i = 1, MAX_BARS do
        local row = CreateFrame('Frame', nil, f)
        row:SetSize(PANEL_W - 14, BAR_H)

        local bg = row:CreateTexture(nil, 'BACKGROUND')
        bg:SetAllPoints(row)
        bg:SetColorTexture(0.08, 0.11, 0.16, 0.42)

        local bar = row:CreateTexture(nil, 'BORDER')
        bar:SetPoint('TOPLEFT', row, 'TOPLEFT', 0, 0)
        bar:SetPoint('BOTTOMLEFT', row, 'BOTTOMLEFT', 0, 0)
        bar:SetWidth(1)
        bar:Hide()
        row.bar = bar

        local icon = row:CreateTexture(nil, 'ARTWORK')
        icon:SetSize(18, 18)
        icon:SetPoint('LEFT', row, 'LEFT', 2, 0)
        icon:SetTexture(FALLBACK_ICON)
        row.icon = icon

        local timeLbl = row:CreateFontString(nil, 'OVERLAY', 'GameFontHighlightSmall')
        timeLbl:SetPoint('RIGHT', row, 'RIGHT', -5, 0)
        if UIStyle and UIStyle.Font then UIStyle.Font(timeLbl, 10, false) end
        timeLbl:SetJustifyH('RIGHT')
        row.timeLbl = timeLbl

        local nameLbl = row:CreateFontString(nil, 'OVERLAY', 'GameFontHighlightSmall')
        nameLbl:SetPoint('LEFT', icon, 'RIGHT', 5, 0)
        nameLbl:SetPoint('RIGHT', timeLbl, 'LEFT', -4, 0)
        if UIStyle and UIStyle.Font then UIStyle.Font(nameLbl, 11, false) end
        nameLbl:SetJustifyH('LEFT')
        nameLbl:SetWordWrap(false)
        row.nameLbl = nameLbl

        row:Hide()
        barRows[i] = row
    end

    -- Multi-column layout rows (Variant B)
    for cIdx = 1, #CATEGORIES do
        local hdr = f:CreateFontString(nil, 'OVERLAY', 'GameFontNormalSmall')
        hdr:SetWidth(COL_W)
        hdr:SetJustifyH('LEFT')
        if UIStyle and UIStyle.Font then UIStyle.Font(hdr, 10, true) end
        hdr:SetTextColor(0.76, 0.83, 0.94)
        hdr:Hide()
        colHeaders[cIdx] = hdr
        colRows[cIdx] = {}
        for rIdx = 1, MAX_COL_ROWS do
            local row = CreateFrame('Frame', nil, f)
            row:SetSize(COL_W, BAR_H)
            local bg = row:CreateTexture(nil, 'BACKGROUND')
            bg:SetAllPoints(row)
            bg:SetColorTexture(0.08, 0.11, 0.16, 0.42)
            local bar = row:CreateTexture(nil, 'BORDER')
            bar:SetPoint('TOPLEFT', row, 'TOPLEFT', 0, 0)
            bar:SetPoint('BOTTOMLEFT', row, 'BOTTOMLEFT', 0, 0)
            bar:SetWidth(1)
            bar:Hide()
            row.bar = bar
            local icon = row:CreateTexture(nil, 'ARTWORK')
            icon:SetSize(18, 18)
            icon:SetPoint('LEFT', row, 'LEFT', 2, 0)
            icon:SetTexture(FALLBACK_ICON)
            row.icon = icon
            local timeLbl = row:CreateFontString(nil, 'OVERLAY', 'GameFontHighlightSmall')
            timeLbl:SetPoint('RIGHT', row, 'RIGHT', -4, 0)
            if UIStyle and UIStyle.Font then UIStyle.Font(timeLbl, 10, false) end
            timeLbl:SetJustifyH('RIGHT')
            row.timeLbl = timeLbl
            local nameLbl = row:CreateFontString(nil, 'OVERLAY', 'GameFontHighlightSmall')
            nameLbl:SetPoint('LEFT', icon, 'RIGHT', 4, 0)
            nameLbl:SetPoint('RIGHT', timeLbl, 'LEFT', -4, 0)
            if UIStyle and UIStyle.Font then UIStyle.Font(nameLbl, 10, false) end
            nameLbl:SetJustifyH('LEFT')
            nameLbl:SetWordWrap(false)
            row.nameLbl = nameLbl
            row:Hide()
            colRows[cIdx][rIdx] = row
        end
    end

    f:SetScript('OnHide', function()
        updateElapsed = 0
        f:SetScript('OnUpdate', nil)
        if filterPopup then filterPopup:Hide() end
    end)

    f:Hide()
    widget = f
    return f
end

local function isLocalSpellKnown(spellId)
    if type(spellId) ~= 'number' then return nil end
    local fn = (type(IsPlayerSpell) == 'function' and IsPlayerSpell)
        or (type(C_SpellBook) == 'table' and type(C_SpellBook.IsSpellKnown) == 'function' and C_SpellBook.IsSpellKnown)
    if not fn then return nil end
    local ok, known = pcall(fn, spellId)
    if not ok then return nil end
    return known == true
end

local function parseTreePoints(points, treeIndex)
    if type(points) ~= 'string' then return nil end
    local t1, t2, t3 = points:match('^(%d+)/(%d+)/(%d+)$')
    if not t1 then return nil end
    if treeIndex == 1 then return tonumber(t1) end
    if treeIndex == 2 then return tonumber(t2) end
    if treeIndex == 3 then return tonumber(t3) end
    return nil
end

local function clearConfirmedTalentsForPlayer(name)
    if type(name) ~= 'string' or name == '' then return end
    for _, def in ipairs(SPELL_DEFS) do
        if def.talentTree then
            confirmedTalentKeys[name .. ':' .. def.key] = nil
        end
    end
end

local function hasTalentCooldown(def, name, unit)
    if not def.talentTree then return true end
    local isSelf = (unit == 'player')
    if not isSelf and type(UnitName) == 'function' then
        local pName = UnitName('player')
        if type(pName) == 'string' and pName ~= '' and name == pName then
            isSelf = true
        end
    end
    if isSelf then
        local known = isLocalSpellKnown(def.id)
        if known ~= nil then return known end
    end
    local exact = exactKnownTalentsByName[name]
    if exact ~= nil then
        return exact[def.key] == true
    end
    local comm = OldKraken.Communication
    local specPoints = nil
    if comm and type(comm.GetRosterSpec) == 'function' then
        local spec = comm:GetRosterSpec(name)
        if type(spec) == 'table' and type(spec.points) == 'string' then
            specPoints = spec.points
            local prevPoints = lastKnownSpecPointsByName[name]
            if prevPoints ~= nil and prevPoints ~= specPoints then
                clearConfirmedTalentsForPlayer(name)
            end
            lastKnownSpecPointsByName[name] = specPoints
        end
    end
    local key = name .. ':' .. def.key
    if confirmedTalentKeys[key] then return true end
    if specPoints then
        local pts = parseTreePoints(specPoints, def.talentTree)
        if pts ~= nil then
            return pts >= (def.talentMin or 1)
        end
    end
    return false
end

local function addUnitSpells(name, classFile, unit, ignoreTalentFilter)
    if type(name) ~= 'string' or name == '' or type(classFile) ~= 'string' then return end
    for _, def in ipairs(SPELL_DEFS) do
        if def.class == classFile and (ignoreTalentFilter or hasTalentCooldown(def, name, unit)) then
            local sName, sIcon = fetchSpellInfo(def.id)
            local key = name .. ':' .. def.key
            rosterByKey[key] = {
                name = name,
                classFile = classFile,
                spellKey = def.key,
                cd = def.cd,
                icon = sIcon or FALLBACK_ICON,
                spellName = sName or def.label or def.key,
            }
        end
    end
end

local function refreshRosterCache()
    rosterByKey = {}
    if type(IsInRaid) == 'function' and IsInRaid() and type(GetNumGroupMembers) == 'function' and type(GetRaidRosterInfo) == 'function' then
        local count = GetNumGroupMembers() or 0
        for i = 1, count do
            local rName, _, _, _, _, classFile = GetRaidRosterInfo(i)
            addUnitSpells(rName, classFile, 'raid' .. i)
        end
    elseif type(UnitName) == 'function' and type(UnitClass) == 'function' then
        local pName = UnitName('player')
        local _, pClass = UnitClass('player')
        addUnitSpells(pName, pClass, 'player')
        if type(IsInGroup) == 'function' and IsInGroup() and type(GetNumGroupMembers) == 'function' then
            local count = math.max(0, (GetNumGroupMembers() or 1) - 1)
            for i = 1, math.min(count, 4) do
                local u = 'party' .. i
                local n = UnitName(u)
                local _, c = UnitClass(u)
                addUnitSpells(n, c, u)
            end
        end
    end
end

local function isTrackedCastUnit(unit)
    if isSecret(unit) or type(unit) ~= 'string' then return false end
    if unit == 'player' then return true end
    local rIdx = unit:match('^raid(%d+)$')
    if rIdx then
        local n = tonumber(rIdx)
        return n ~= nil and n >= 1 and n <= 40
    end
    local pIdx = unit:match('^party(%d+)$')
    if pIdx then
        local n = tonumber(pIdx)
        return n ~= nil and n >= 1 and n <= 4
    end
    return false
end

local function registerGroupCastEvents()
    if not eventFrame then return end
    local cfg = getSettings()
    local shouldTrack = (cfg and cfg.enabled == true) and not RC._sampleShown
    if shouldTrack then
        if type(eventFrame.RegisterEvent) == 'function' then
            pcall(eventFrame.RegisterEvent, eventFrame, 'UNIT_SPELLCAST_SUCCEEDED')
        end
    else
        if type(eventFrame.UnregisterEvent) == 'function' then
            pcall(eventFrame.UnregisterEvent, eventFrame, 'UNIT_SPELLCAST_SUCCEEDED')
        end
    end
end

local function readLocalCooldownDuration(spellId, fallbackCd)
    if isSecret(spellId) or type(spellId) ~= 'number' then return fallbackCd end
    if not (C_Spell and type(C_Spell.GetSpellCooldown) == 'function') then return fallbackCd end
    local ok, info = pcall(C_Spell.GetSpellCooldown, spellId)
    if not ok or isSecret(info) or type(info) ~= 'table' then return fallbackCd end
    local d = info.duration
    if isSecret(d) or type(d) ~= 'number' then return fallbackCd end
    local rounded = math.floor(d + 0.5)
    if rounded >= 10 and rounded <= 7200 then
        return rounded
    end
    return fallbackCd
end

local function broadcastLocalCast(def, cd)
    if RC._sampleShown or not def then return false end
    local inRaid = type(IsInRaid) == 'function' and IsInRaid()
    local inGroup = type(IsInGroup) == 'function' and IsInGroup()
    if not (inRaid or inGroup) then return false end
    local comm = OldKraken.Communication
    if not comm or type(comm.SendProtocol) ~= 'function' then return false end
    local now = nowClock()
    local prev = lastSentBySpell[def.key]
    if prev and (now - prev) < 1 then return false end
    lastSentBySpell[def.key] = now
    local ok = comm:SendProtocol('RCD', def.key .. '^' .. tostring(cd or def.cd))
    return ok == true
end

local function resolveSenderIdentity(sender)
    if isSecret(sender) or type(sender) ~= 'string' or sender == '' then return nil, nil end
    local shortSender = sender:match('^([^%-]+)') or sender
    local pName = type(UnitName) == 'function' and UnitName('player') or nil
    if not isSecret(pName) and type(pName) == 'string' and pName ~= '' then
        if sender == pName or shortSender == pName then
            local _, cf = type(UnitClass) == 'function' and UnitClass('player')
            return pName, (not isSecret(cf) and cf) or nil
        end
    end
    if type(IsInRaid) == 'function' and IsInRaid() and type(GetNumGroupMembers) == 'function' and type(GetRaidRosterInfo) == 'function' then
        local count = GetNumGroupMembers() or 0
        for i = 1, count do
            local rName, _, _, _, _, cf = GetRaidRosterInfo(i)
            if not isSecret(rName) and type(rName) == 'string' and rName ~= '' then
                local rShort = rName:match('^([^%-]+)') or rName
                if sender == rName or shortSender == rShort then
                    return rName, (not isSecret(cf) and cf) or nil
                end
            end
        end
    elseif type(IsInGroup) == 'function' and IsInGroup() and type(GetNumGroupMembers) == 'function' and type(UnitName) == 'function' then
        local count = math.max(0, (GetNumGroupMembers() or 1) - 1)
        for i = 1, math.min(count, 4) do
            local u = 'party' .. i
            local uName = UnitName(u)
            if not isSecret(uName) and type(uName) == 'string' and uName ~= '' then
                local uShort = uName:match('^([^%-]+)') or uName
                if sender == uName or shortSender == uShort then
                    local _, cf = type(UnitClass) == 'function' and UnitClass(u)
                    return uName, (not isSecret(cf) and cf) or nil
                end
            end
        end
    end
    return nil, nil
end

function RC:ApplyRemoteCast(sender, spellKey, cdSeconds)
    if self._sampleShown then return false end
    if isSecret(sender) or type(sender) ~= 'string' or sender == '' then return false end
    if isSecret(spellKey) or type(spellKey) ~= 'string' then return false end
    if isSecret(cdSeconds) then return false end
    local def = defByKey[spellKey]
    if not def then return false end
    local cd = tonumber(cdSeconds)
    if not cd or math.floor(cd) ~= cd or cd < 10 or cd > 7200 then return false end
    local name, classFile = resolveSenderIdentity(sender)
    if not name or name == '' then return false end
    local now = nowClock()
    local key = name .. ':' .. def.key
    local prevRemote = lastRemoteByKey[key]
    if prevRemote and (now - prevRemote) < 2 then return false end
    lastRemoteByKey[key] = now
    local sName, sIcon = fetchSpellInfo(def.id)
    if def.talentTree then
        confirmedTalentKeys[key] = true
        if not rosterByKey[key] then
            rosterByKey[key] = {
                name = name,
                classFile = classFile or def.class,
                spellKey = def.key,
                cd = cd,
                icon = sIcon or FALLBACK_ICON,
                spellName = sName or def.label or def.key,
            }
        end
    end
    activeTimers[key] = {
        name = name,
        classFile = classFile or def.class,
        spellKey = def.key,
        icon = sIcon or FALLBACK_ICON,
        spellName = sName or def.label or def.key,
        cd = cd,
        expiresAt = now + cd,
    }
    if widget and widget:IsShown() then
        self:RefreshUI()
    end
    return true
end

local function buildLocalKnownPayload()
    local foundAnyApi = false
    local learned = {}
    for _, def in ipairs(SPELL_DEFS) do
        if def.talentTree then
            local known = isLocalSpellKnown(def.id)
            if known ~= nil then
                foundAnyApi = true
                if known == true then
                    learned[#learned + 1] = def.key
                end
            end
        end
    end
    if not foundAnyApi then return nil end
    if #learned == 0 then return '-' end
    return table.concat(learned, ',')
end

local function broadcastLocalKnownTalents(force)
    if RC._sampleShown then return false end
    local inRaid = type(IsInRaid) == 'function' and IsInRaid()
    local inGroup = type(IsInGroup) == 'function' and IsInGroup()
    if not (inRaid or inGroup) then return false end
    local comm = OldKraken.Communication
    if not comm or type(comm.SendProtocol) ~= 'function' then return false end
    local payload = buildLocalKnownPayload()
    if not payload then return false end
    local now = nowClock()
    if not force and payload == lastKnownPayloadSent and (now - lastKnownBroadcastAt) < 10 then
        return false
    end
    local ok = comm:SendProtocol('RCDK', payload)
    if ok == true then
        lastKnownPayloadSent = payload
        lastKnownBroadcastAt = now
        return true
    end
    return false
end

function RC:ReceiveKnownSync(sender, _, payload)
    if self._sampleShown then return false end
    if isSecret(sender) or type(sender) ~= 'string' or sender == '' or #sender > 128 then return false end
    if isSecret(payload) or type(payload) ~= 'string' or payload == '' or #payload > 128 then return false end
    local name = resolveSenderIdentity(sender)
    if not name or name == '' then return false end
    local map = {}
    if payload ~= '-' then
        for token in payload:gmatch('[^,]+') do
            local def = defByKey[token]
            if not def or not def.talentTree then return false end
            map[token] = true
        end
    end
    exactKnownTalentsByName[name] = map
    clearConfirmedTalentsForPlayer(name)
    if widget and widget:IsShown() then
        refreshRosterCache()
        self:RefreshUI()
    end
    return true
end

function RC:ReceiveSync(sender, _, payload)
    if isSecret(sender) or type(sender) ~= 'string' or sender == '' or #sender > 128 then return false end
    if isSecret(payload) or type(payload) ~= 'string' or payload == '' or #payload > 64 then return false end
    local spellKey, cdRaw = payload:match('^([a-z_]+)%^(%d+)$')
    if not spellKey then return false end
    return self:ApplyRemoteCast(sender, spellKey, cdRaw)
end

function RC:RecordCast(unit, spellId, overrideName, overrideClass)
    if isSecret(spellId) then return false end
    local def = matchSpellDef(spellId)
    if not def then return false end
    local name = (not isSecret(overrideName)) and overrideName or nil
    local classFile = (not isSecret(overrideClass)) and overrideClass or nil
    if unit ~= nil and isSecret(unit) then
        if not name or name == '' then return false end
    else
        if (not name or name == '') and unit and type(UnitName) == 'function' then
            name = UnitName(unit)
        end
        if (not classFile or classFile == '') and unit and type(UnitClass) == 'function' then
            local _, cf = UnitClass(unit)
            classFile = cf
        end
    end
    if isSecret(name) or type(name) ~= 'string' or name == '' then return false end
    if isSecret(classFile) then classFile = nil end
    local sName, sIcon = fetchSpellInfo(def.id)
    local now = nowClock()
    local key = name .. ':' .. def.key
    if not self._sampleShown and def.talentTree then
        confirmedTalentKeys[key] = true
        if not rosterByKey[key] then
            rosterByKey[key] = {
                name = name,
                classFile = classFile or def.class,
                spellKey = def.key,
                cd = def.cd,
                icon = sIcon or FALLBACK_ICON,
                spellName = sName or def.label or def.key,
            }
        end
    end
    local cd = def.cd
    if unit == 'player' then
        cd = readLocalCooldownDuration(spellId, def.cd)
    end
    local timerEntry = {
        name = name,
        classFile = classFile or def.class,
        spellKey = def.key,
        icon = sIcon or FALLBACK_ICON,
        spellName = sName or def.label or def.key,
        cd = cd,
        expiresAt = now + cd,
    }
    activeTimers[key] = timerEntry
    if unit == 'player' then
        if C_Timer and type(C_Timer.After) == 'function' and not self._sampleShown then
            local castNow = now
            C_Timer.After(0.05, function()
                if RC._sampleShown then return end
                if activeTimers[key] ~= timerEntry then return end
                local realCd = readLocalCooldownDuration(spellId, cd)
                timerEntry.cd = realCd
                timerEntry.expiresAt = castNow + realCd
                if widget and widget:IsShown() then RC:RefreshUI() end
                broadcastLocalCast(def, realCd)
            end)
        else
            broadcastLocalCast(def, cd)
        end
    end
    if widget and widget:IsShown() then
        self:RefreshUI()
    end
    return true
end

function RC:GetActiveTimers()
    return activeTimers
end

function RC:GetSpellDefs()
    return SPELL_DEFS
end

function RC:Show()
    local cfg = getSettings()
    if cfg then cfg.enabled = true end
    local f = createWidget()
    if not f then return false end
    if self._sampleShown then
        activeTimers = {}
        self._sampleShown = false
    end
    refreshRosterCache()
    registerGroupCastEvents()
    f:Show()
    self:RefreshUI()
    return true
end

function RC:Hide()
    local cfg = getSettings()
    if cfg then cfg.enabled = false end
    if self._sampleShown then
        activeTimers = {}
        self._sampleShown = false
    end
    registerGroupCastEvents()
    if widget then widget:Hide() end
    return true
end

function RC:Toggle()
    if widget and widget:IsShown() then
        return self:Hide()
    end
    return self:Show()
end

function RC:IsEnabled()
    local cfg = getSettings()
    return cfg and cfg.enabled == true or false
end

function RC:SetEnabled(enabled)
    local cfg = getSettings()
    if cfg then cfg.enabled = (enabled == true) end
    if enabled == true then
        if type(IsInRaid) == 'function' and IsInRaid() then
            return self:Show()
        end
        return true
    end
    return self:Hide()
end

function RC:IsLocked()
    local cfg = getSettings()
    return cfg and cfg.locked == true or false
end

function RC:ToggleLock()
    local cfg = getSettings()
    local nextLocked = not (cfg and cfg.locked == true)
    if cfg then cfg.locked = nextLocked end
    updateHeaderButtons()
    return nextLocked
end

function RC:ToggleLayout()
    local cfg = getSettings()
    local nextLayout = 'columns'
    if cfg and cfg.layout == 'columns' then
        nextLayout = 'compact'
    end
    if cfg then cfg.layout = nextLayout end
    if widget and widget:IsShown() then
        self:RefreshUI()
    end
    return nextLayout
end

function RC:GetScale()
    local cfg = getSettings()
    return clampScale(cfg and cfg.scale or 1)
end

function RC:SetScale(value)
    local nextScale = clampScale(value)
    local cfg = getSettings()
    if cfg then cfg.scale = nextScale end
    if widget and widget.SetScale then widget:SetScale(nextScale) end
    return nextScale
end

function RC:Reset()
    activeTimers = {}
    confirmedTalentKeys = {}
    exactKnownTalentsByName = {}
    lastKnownSpecPointsByName = {}
    lastRemoteByKey = {}
    lastKnownPayloadSent = nil
    lastKnownBroadcastAt = 0
    local cfg = getSettings()
    if cfg then
        cfg.point, cfg.x, cfg.y, cfg.scale = 'TOPRIGHT', -260, -180, 1
    end
    if widget then
        if widget.SetScale then widget:SetScale(1) end
        widget:ClearAllPoints()
        widget:SetPoint('TOPRIGHT', UIParent, 'TOPRIGHT', -260, -180)
        if widget:IsShown() then self:RefreshUI() end
    end
end

function RC:ShowSample(mode)
    activeTimers = {}
    rosterByKey = {}
    local now = nowClock()
    local activeSamples
    if mode == '20' then
        -- Realistic 20-man raid roster: EVERY class gets ALL of its real cooldowns (36 total)
        local raid20 = {
            { name = 'Tarkan Windfury',  classFile = 'WARRIOR' },
            { name = 'Bran Oakbreaker',  classFile = 'WARRIOR' },
            { name = 'Garrick Ironfist', classFile = 'WARRIOR' },
            { name = 'Zoria Lightborn',  classFile = 'PALADIN' },
            { name = 'Alden Sunward',    classFile = 'PALADIN' },
            { name = 'Maren Dawnshield', classFile = 'PALADIN' },
            { name = 'Lyra Greenleaf',   classFile = 'DRUID'   },
            { name = 'Sylvi Morningdew', classFile = 'DRUID'   },
            { name = 'Rowan Mossbark',   classFile = 'DRUID'   },
            { name = 'Bram Duskweaver',  classFile = 'PRIEST'  },
            { name = 'Sera Whitefeather',classFile = 'PRIEST'  },
            { name = 'Vael Graymane',    classFile = 'SHAMAN'  },
            { name = 'Torin Stormcall',  classFile = 'SHAMAN'  },
            { name = 'Kael Ashbinder',   classFile = 'WARLOCK' },
            { name = 'Corvus Nightwing', classFile = 'WARLOCK' },
        }
        for _, m in ipairs(raid20) do
            addUnitSpells(m.name, m.classFile, nil, true)
        end
        activeSamples = {
            { name = 'Tarkan Windfury',  classFile = 'WARRIOR', def = defByKey.shield_wall,    rem = 1120 },
            { name = 'Bran Oakbreaker',  classFile = 'WARRIOR', def = defByKey.last_stand,     rem = 245  },
            { name = 'Lyra Greenleaf',   classFile = 'DRUID',   def = defByKey.rebirth,        rem = 950  },
            { name = 'Sylvi Morningdew', classFile = 'DRUID',   def = defByKey.innervate,      rem = 142  },
            { name = 'Bram Duskweaver',  classFile = 'PRIEST',  def = defByKey.power_infusion, rem = 68   },
            { name = 'Sera Whitefeather',classFile = 'PRIEST',  def = defByKey.power_infusion, rem = 155  }, -- shows 0 ready on icon!
        }
    else
        addUnitSpells('TankOne', 'WARRIOR', nil, true)
        addUnitSpells('DruidOne', 'DRUID', nil, true)
        activeSamples = {
            { name = 'TankOne',  classFile = 'WARRIOR', def = defByKey.shield_wall, rem = 420 },
            { name = 'DruidOne', classFile = 'DRUID',   def = defByKey.rebirth,     rem = 95  },
            { name = 'DruidOne', classFile = 'DRUID',   def = defByKey.innervate,   rem = 24  },
        }
    end
    for _, sm in ipairs(activeSamples) do
        local sName, sIcon = fetchSpellInfo(sm.def.id)
        local key = sm.name .. ':' .. sm.def.key
        activeTimers[key] = {
            name = sm.name,
            classFile = sm.classFile,
            spellKey = sm.def.key,
            icon = sIcon or FALLBACK_ICON,
            spellName = sName or sm.def.label or sm.def.key,
            cd = sm.def.cd,
            expiresAt = now + sm.rem,
        }
    end
    local f = createWidget()
    if not f then return false end
    self._sampleShown = true
    registerGroupCastEvents()
    f:Show()
    self:RefreshUI()
    return true
end

function RC:Initialize()
    if eventFrame then return end
    if type(CreateFrame) ~= 'function' then return end
    eventFrame = CreateFrame('Frame')
    eventFrame:SetScript('OnEvent', function(_, event, unit, _, spellId)
        if event == 'GROUP_ROSTER_UPDATE' or event == 'PLAYER_ENTERING_WORLD' then
            local inRaid = type(IsInRaid) == 'function' and IsInRaid()
            local cfg = getSettings()
            if RC._sampleShown then
                if not inRaid then return end
                activeTimers = {}
                RC._sampleShown = false
                refreshRosterCache()
                registerGroupCastEvents()
                if cfg and cfg.enabled == true then
                    if not (widget and widget:IsShown()) then
                        local f = createWidget()
                        if f then f:Show() end
                    end
                    if widget and widget:IsShown() then RC:RefreshUI() end
                elseif widget and widget:IsShown() then
                    widget:Hide()
                end
                return
            end
            refreshRosterCache()
            registerGroupCastEvents()
            broadcastLocalKnownTalents(false)
            if cfg and cfg.enabled == true then
                if inRaid then
                    if not (widget and widget:IsShown()) then
                        local f = createWidget()
                        if f then f:Show() end
                    end
                    if widget and widget:IsShown() then RC:RefreshUI() end
                elseif widget and widget:IsShown() then
                    widget:Hide()
                end
            elseif widget and widget:IsShown() then
                RC:RefreshUI()
            end
        elseif event == 'UNIT_SPELLCAST_SUCCEEDED' then
            local cfg = getSettings()
            if RC._sampleShown or not (cfg and cfg.enabled == true) then return end
            if not isTrackedCastUnit(unit) then return end
            if unit == 'player' and selfCastFrame then return end
            RC:RecordCast(unit, spellId)
        end
    end)
    if type(eventFrame.RegisterEvent) == 'function' then
        pcall(eventFrame.RegisterEvent, eventFrame, 'GROUP_ROSTER_UPDATE')
        pcall(eventFrame.RegisterEvent, eventFrame, 'PLAYER_ENTERING_WORLD')
    end
    -- Lightweight self-cast listener broadcasts own CDs to the raid even when panel is hidden
    selfCastFrame = CreateFrame('Frame')
    selfCastFrame:SetScript('OnEvent', function(_, _, unit, _, spellId)
        if unit ~= 'player' or RC._sampleShown then return end
        local inRaid = type(IsInRaid) == 'function' and IsInRaid()
        local inGroup = type(IsInGroup) == 'function' and IsInGroup()
        if not (inRaid or inGroup) then return end
        RC:RecordCast('player', spellId)
    end)
    if type(selfCastFrame.RegisterUnitEvent) == 'function' then
        pcall(selfCastFrame.RegisterUnitEvent, selfCastFrame, 'UNIT_SPELLCAST_SUCCEEDED', 'player')
    end
    refreshRosterCache()
    registerGroupCastEvents()
    broadcastLocalKnownTalents(true)
    local cfg = getSettings()
    if cfg and cfg.enabled == true and type(IsInRaid) == 'function' and IsInRaid() then
        self:Show()
    end
end

if OldKraken.Communication and type(OldKraken.Communication.RegisterHandler) == 'function' then
    OldKraken.Communication:RegisterHandler('RCD', function(sender, _, payload)
        RC:ReceiveSync(sender, nil, payload)
    end)
    OldKraken.Communication:RegisterHandler('RCDK', function(sender, _, payload)
        RC:ReceiveKnownSync(sender, nil, payload)
    end)
end

if type(OldKraken.On) == 'function' then
    OldKraken:On('INITIALIZED', function() RC:Initialize() end)
    OldKraken:On('ROSTER_ADDON_CHANGED', function()
        if not RC._sampleShown then
            broadcastLocalKnownTalents(false)
            if widget and widget:IsShown() then
                refreshRosterCache()
                RC:RefreshUI()
            end
        end
    end)
end
