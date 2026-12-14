from pathlib import Path
from lupa.lua51 import LuaRuntime

root = Path(__file__).resolve().parents[1]
lua = LuaRuntime(unpack_returned_tuples=True)

lua.execute('''
OldKraken = { version = "0.5.10-alpha.1", Translate = function(s) return s end }
UISpecialFrames = {}
local listeners = {}
function OldKraken:On(ev, fn)
    listeners[ev] = listeners[ev] or {}
    table.insert(listeners[ev], fn)
end
function OldKraken:Fire(ev, ...)
    for _, fn in ipairs(listeners[ev] or {}) do fn(...) end
end
function OldKraken:InvitePlayer(name)
    _G._invited = name
end

local function makeWidget(kind, name, parent)
    local w = {
        _kind = kind,
        _name = name,
        _parent = parent,
        _text = '',
        _visible = true,
        _scripts = {},
        _messages = {},
        _clearCount = 0,
        _scrollRectUpdates = 0,
    }
    function w:SetPoint() end
    function w:SetAllPoints() end
    function w:SetSize(width, height) self.width = width; self.height = height end
    function w:SetHeight(h) self.height = h end
    function w:SetWidth(width) self.width = width end
    function w:SetFrameStrata() end
    function w:EnableMouse() end
    function w:SetMovable() end
    function w:RegisterForDrag() end
    function w:SetAutoFocus() end
    function w:SetMultiLine(v) self._multiLine = v end
    function w:SetFont() end
    function w:SetTextColor() end
    function w:SetJustifyH() end
    function w:SetFading() end
    function w:SetMaxLines() end
    function w:SetIndentedWordWrap() end
    function w:EnableMouseWheel() end
    function w:SetHyperlinksEnabled() end
    function w:SetScrollChild() end
    function w:Show() self._visible = true end
    function w:Hide() self._visible = false end
    function w:SetShown(v) self._visible = not not v end
    function w:IsVisible() return self._visible end
    function w:SetText(t) self._text = t or '' end
    function w:GetText() return self._text end
    function w:ClearFocus() end
    function w:SetFocus() end
    function w:HighlightText() end
    function w:Clear() self._messages = {}; self._clearCount = self._clearCount + 1 end
    function w:AddMessage(m) table.insert(self._messages, m) end
    function w:ScrollToBottom() end
    function w:UpdateScrollChildRect() self._scrollRectUpdates = self._scrollRectUpdates + 1 end
    function w:RegisterEvent(e) self._events = self._events or {}; self._events[e] = true end
    function w:SetScript(ev, fn) self._scripts[ev] = fn end
    if name then _G[name] = w end
    return w
end

local createdFrames = {}
UIParent = makeWidget('Frame', 'UIParent')
function CreateFrame(kind, name, parent)
    local f = makeWidget(kind, name, parent)
    table.insert(createdFrames, f)
    return f
end
_G._createdFrames = createdFrames

local registeredPages = {}
local hubState = { visible = false, currentPage = nil }
OldKraken.UIHub = {
    frame = { IsVisible = function() return hubState.visible end, IsShown = function() return hubState.visible end },
    RegisterPage = function(_, key, title, shortcut, create)
        registeredPages[key] = { title = title, shortcut = shortcut, create = create }
    end,
    ShowPage = function(_, key)
        hubState.visible = true
        hubState.currentPage = key
    end,
    Toggle = function(self, key)
        if hubState.visible and hubState.currentPage == key then
            hubState.visible = false
        else
            self:ShowPage(key)
        end
    end,
}
OldKraken.UIHub.__index = OldKraken.UIHub
setmetatable(OldKraken.UIHub, {
    __index = function(_, k)
        if k == 'currentPage' then return hubState.currentPage end
    end
})

OldKraken.UIStyle = {
    Window = function() end,
    Button = function() end,
    Input = function() end,
    ScrollBar = function() end,
    FontPath = function() return 'Fonts\\\\FRIZQT__.TTF' end,
    PanelFrame = function(_, _) return makeWidget('Frame') end,
    Label = function(parent, text)
        local l = makeWidget('FontString', nil, parent)
        l:SetText(text)
        table.insert(createdFrames, l)
        return l
    end,
}

RAID_CLASS_COLORS = {
    WARRIOR = { r = 0.78, g = 0.61, b = 0.43 },
    MAGE = { r = 0.25, g = 0.78, b = 0.92 },
}

local currentGuild = 'Old Kraken'
local currentTime = 1700000000
GetGuildInfo = function() return currentGuild end
GetServerTime = function() return currentTime end
_G._rosterScans = 0
GetNumGuildMembers = function() return 2, 1 end
GetGuildRosterInfo = function(i)
    _G._rosterScans = _G._rosterScans + 1
    if i == 1 then return 'Noxter-Forever', nil, nil, nil, nil, nil, nil, nil, true, nil, 'WARRIOR' end
    return 'Veles-Forever', nil, nil, nil, nil, nil, nil, nil, false, nil, 'MAGE'
end
GetPlayerInfoByGUID = function(guid)
    if guid == 'Player-1' then return 'Warrior', 'WARRIOR' end
    if guid == 'Player-2' then return 'Mage', 'MAGE' end
end

_G._sent = {}
SendChatMessage = function(msg, ch)
    table.insert(_G._sent, { msg = msg, ch = ch })
end

_G._registeredPages = registeredPages
_G._setGuild = function(g) currentGuild = g end
_G._setTime = function(t) currentTime = t end
''')

lua.execute((root / 'Database.lua').read_text(encoding='utf-8'))
lua.execute('OldKraken.Database.Initialize()')
lua.execute((root / 'GuildChat.lua').read_text(encoding='utf-8'))

lua.execute('''
assert(_G._registeredPages.chat ~= nil, 'chat page must be registered in UIHub')
assert(_G._registeredPages.chat.shortcut == '02', 'chat shortcut must be 02')
assert(BINDING_HEADER_OLDKRAKEN == 'Old Kraken', 'binding header must be set')
assert(type(BINDING_NAME_OLDKRAKEN_TOGGLE_CHAT) == 'string', 'toggle chat binding name must be set')

local chat = OldKraken.GuildChat
assert(chat:RecordMessage('Старе повідомлення', 'Noxter-Forever', 'Player-1', 1700000000 - 8 * 86400) == true)
assert(chat:RecordMessage('Привіт з |cffa335ee|Hitem:12345|h[Оніксія]|h|r!', 'Veles-Forever', 'Player-2', 1700000000) == true)

local entries, total = chat:GetEntries()
assert(total == 1 and #entries == 1, '8-day-old entry must be pruned on 7-day retention')
assert(entries[1].a == 'Veles', 'realm suffix must be stripped from author')
assert(entries[1].c == 'MAGE', 'classFile must be captured')

local matched, totalAll = chat:GetEntries('оніксія')
assert(#matched == 1 and totalAll == 1, 'search must strip item link codes and match case-insensitively')

local none = chat:GetEntries('відсутнє')
assert(#none == 0, 'non-matching search must return empty list')

local plain = chat:FormatPlainText(matched)
assert(string.find(plain, '[Veles]: Привіт з [Оніксія]!', 1, true) ~= nil, 'plain text export must strip link markup')

-- Scope isolation across guilds
_G._setGuild('Other Guild')
assert(chat:RecordMessage('Інша гільдія', 'Someone', nil, 1700000000) == true)
local otherEntries, otherTotal = chat:GetEntries()
assert(otherTotal == 1 and otherEntries[1].a == 'Someone')

_G._setGuild('Old Kraken')
local okEntries, okTotal = chat:GetEntries()
assert(okTotal == 1 and okEntries[1].a == 'Veles', 'guilds must have isolated chat histories')

-- Cap at 2000 entries with amortized batch trim
for i = 1, 2005 do
    chat:RecordMessage('msg ' .. i, 'Tester', nil, 1700000000)
end
local capped, cappedTotal = chat:GetEntries()
assert(cappedTotal <= 2000 and cappedTotal == #capped and cappedTotal >= 1900, 'entries must stay within 2000 cap via batch trim')

-- Send message & ClearHistory
assert(chat:SendMessage('  Тестове повідомлення  ') == true)
assert(#_G._sent == 1 and _G._sent[1].msg == 'Тестове повідомлення' and _G._sent[1].ch == 'GUILD')
assert(chat:SendMessage('   ') == false)

assert(chat:ClearHistory() == true)
local afterClear, totalAfterClear = chat:GetEntries()
assert(totalAfterClear == 0 and #afterClear == 0, 'ClearHistory must empty current guild bucket')

-- Page creation & Toggle
local page = _G._registeredPages.chat.create(UIParent)
assert(page ~= nil and page.width == 900 and page.height == 608, 'chat page UI must build with explicit hub dimensions')
assert(chat:Toggle() == true)
assert(OldKraken.UIHub.frame:IsVisible() == true and OldKraken.UIHub.currentPage == 'chat')
assert(chat:Toggle() == true)
assert(OldKraken.UIHub.frame:IsVisible() == false)

-- Incremental feed update (no feed:Clear() on new message when page is visible)
chat:RecordMessage('Початкове', 'Noxter-Forever', 'Player-1', 1700000000)
page:Show()
page._scripts.OnShow(page)
local feed = OldKrakenGuildChatFeed
local clearsBefore = feed._clearCount
local msgsBefore = #feed._messages

-- Find eventFrame registered for CHAT_MSG_GUILD and fire with guid in arg12
local eventFrame
for _, f in ipairs(_G._createdFrames) do
    if f._events and f._events.CHAT_MSG_GUILD then eventFrame = f; break end
end
assert(eventFrame ~= nil, 'CHAT_MSG_GUILD event frame must exist')
eventFrame._scripts.OnEvent(eventFrame, 'CHAT_MSG_GUILD', 'Нове через подію', 'Veles-Forever', nil, nil, nil, nil, nil, nil, nil, nil, nil, 'Player-2')
assert(feed._clearCount == clearsBefore, 'new message while visible must not Clear() feed')
assert(#feed._messages == msgsBefore + 1, 'new message must be appended incrementally')
local lastEntries = chat:GetEntries()
assert(lastEntries[#lastEntries].c == 'MAGE', 'arg12 guid must resolve class via GetPlayerInfoByGUID')

-- Class cache avoids repeated roster scans when GUID is absent
eventFrame._scripts.OnEvent(eventFrame, 'GUILD_ROSTER_UPDATE')
_G._rosterScans = 0
chat:RecordMessage('Без GUID 1', 'Noxter-Forever', nil, 1700000001)
local scansAfterFirst = _G._rosterScans
chat:RecordMessage('Без GUID 2', 'Noxter-Forever', nil, 1700000002)
assert(scansAfterFirst > 0 and _G._rosterScans == scansAfterFirst, 'classCache must prevent repeated roster scans')
eventFrame._scripts.OnEvent(eventFrame, 'GUILD_ROSTER_UPDATE')
chat:RecordMessage('Без GUID після апдейту', 'Noxter-Forever', nil, 1700000003)
assert(_G._rosterScans > scansAfterFirst, 'GUILD_ROSTER_UPDATE must invalidate classCache')

-- Copy dialog EditBox height scales for 2000-line export, and feed syncs when cap prunes oldest batch
chat:ClearHistory()
for i = 1, 2000 do
    chat:RecordMessage('Експорт рядок ' .. i, 'Noxter-Forever', 'Player-1', 1700000000 + i)
end
page._scripts.OnShow(page)
chat:RecordMessage('Експорт рядок 2001', 'Noxter-Forever', 'Player-1', 1700002001)
local afterCapEntries, afterCapTotal = chat:GetEntries()
assert(afterCapTotal == 1900 and afterCapEntries[1].m ~= 'Експорт рядок 1', 'oldest batch must be pruned from DB at cap')
local clearsAt2001 = feed._clearCount
chat:RecordMessage('Експорт рядок 2002', 'Noxter-Forever', 'Player-1', 1700002002)
assert(feed._clearCount == clearsAt2001, 'subsequent message after batch trim must append incrementally without Clear()')
-- Repeated batch trim cycle: 2003..2101 -> 2000, then 2102 -> 1900
for i = 2003, 2101 do
    chat:RecordMessage('Експорт рядок ' .. i, 'Noxter-Forever', 'Player-1', 1700000000 + i)
end
local _, totalAt2101 = chat:GetEntries()
assert(totalAt2101 == 2000 and feed._clearCount == clearsAt2001, '99 messages after trim must reach 2000 incrementally without Clear()')
chat:RecordMessage('Експорт рядок 2102', 'Noxter-Forever', 'Player-1', 1700002102)
local _, totalAt2102 = chat:GetEntries()
assert(totalAt2102 == 1900 and feed._clearCount == clearsAt2001 + 1, 'second threshold crossing must batch-trim back to 1900')
local foundPrunedInFeed = false
for _, line in ipairs(feed._messages) do
    if string.find(line, 'Експорт рядок 1|', 1, true) or string.match(line, 'Експорт рядок 1$') then
        foundPrunedInFeed = true
        break
    end
end
assert(not foundPrunedInFeed, 'oldest pruned entry must not remain in visible feed')
assert(string.find(feed._messages[#feed._messages], 'Експорт рядок 2102', 1, true) ~= nil, 'newest entry must be in visible feed')
local copyBtn
for _, f in ipairs(_G._createdFrames) do
    if f._kind == 'Button' and f._text == 'Копіювати' then copyBtn = f; break end
end
assert(copyBtn ~= nil, 'copy button must exist')
copyBtn._scripts.OnClick(copyBtn)
local copyDlg = OldKrakenGuildChatCopyDialog
local copyScroll = OldKrakenGuildChatCopyScroll
assert(copyDlg ~= nil and copyDlg.edit ~= nil, 'copy dialog and editBox must exist')
copyBtn._scripts.OnClick(copyBtn)
local copySpecialCount = 0
for _, n in ipairs(UISpecialFrames or {}) do
    if n == 'OldKrakenGuildChatCopyDialog' then copySpecialCount = copySpecialCount + 1 end
end
assert(copySpecialCount == 1, 'OldKrakenGuildChatCopyDialog must be registered once in UISpecialFrames')
assert(copyDlg.edit.height >= 1901 * 15, 'copy EditBox height must expand for 1901+ messages')
assert(copyScroll._scrollRectUpdates >= 1, 'ScrollFrame UpdateScrollChildRect must be called')

-- INITIALIZED prunes expired entries in inactive guild buckets and preserves fresh ones
_G._setGuild('Inactive Guild')
chat:RecordMessage('Старе неактивне', 'Oldie', nil, 1700000000 - 9 * 86400)
chat:RecordMessage('Свіже неактивне', 'Freshie', nil, 1700000000)
_G._setGuild('Old Kraken')
OldKraken.Database.Initialize()
OldKraken:Fire('INITIALIZED')
_G._setGuild('Inactive Guild')
local inactiveEntries, inactiveTotal = chat:GetEntries()
assert(inactiveTotal == 1 and inactiveEntries[1].a == 'Freshie', 'INITIALIZED must prune expired entries in inactive guild buckets too')

-- ItemLinkLocale integration translates item links in feed, search, and plain export
OldKraken.ItemLinkLocale = {
    LocalizeMessage = function(_, msg, noReq)
        assert(noReq == true, 'GuildChat must pass noRequest=true during render/search/export')
        return (string.gsub(msg, '%[Оніксія%]', '[Onyxia]'))
    end
}
_G._setGuild('Old Kraken')
chat:ClearHistory()
chat:RecordMessage('Лінк |cffa335ee|Hitem:12345|h[Оніксія]|h|r тест', 'Veles-Forever', 'Player-2', 1700000000)
page._scripts.OnShow(page)
assert(string.find(feed._messages[#feed._messages], '[Onyxia]', 1, true) ~= nil, 'feed must display localized item link')
local locSearch = chat:GetEntries('onyxia')
assert(#locSearch == 1, 'search must match localized item name')
assert(string.find(chat:FormatPlainText(locSearch), '[Onyxia]', 1, true) ~= nil, 'plain export must use localized item name')

-- GroupFinderChat announcement formatting & link click integration
local openedGroups = false
OldKraken.GroupFinder = { Show = function(_, tab) openedGroups = (tab == 'all') end }
OldKraken.GroupFinderChat = {
    FormatAnnouncement = function(_, msg)
        if string.find(msg, 'LFG ', 1, true) then
            return '|cff2ec4b6»»» Old Kraken|r |Holdkraken:groups|h[Відкрити групи]|h'
        end
    end
}
chat:RecordMessage('LFG Мертві копальні — Old Kraken', 'Miwa-Forever', 'Player-2', 1700000001)
assert(string.find(feed._messages[#feed._messages], 'oldkraken:groups', 1, true) ~= nil, 'feed must format Old Kraken announcements with clickable link')
feed._scripts.OnHyperlinkClick(feed, 'oldkraken:groups', '[Відкрити групи]', 'LeftButton')
assert(openedGroups == true, 'clicking oldkraken:groups in GuildChat must open GroupFinder')

-- ClearHistory on open page immediately clears feed and Copy export
chat:ClearHistory()
assert(#feed._messages == 1 and string.find(feed._messages[1], 'порожня', 1, true) ~= nil, 'open feed must show empty placeholder after ClearHistory')
copyBtn._scripts.OnClick(copyBtn)
assert(copyDlg.edit:GetText() == '', 'Copy export must be empty after ClearHistory')

-- Incremental update with active search
local searchBox, countLabel
for _, f in ipairs(_G._createdFrames) do
    if f._kind == 'EditBox' and f.width == 400 then searchBox = f end
    if f._kind == 'FontString' and string.find(f._text or '', 'Показано', 1, true) then countLabel = f end
end
assert(searchBox ~= nil and countLabel ~= nil, 'searchBox and countLabel must exist')
chat:RecordMessage('Звичайне повідомлення', 'Noxter-Forever', 'Player-1', 1700000010)
chat:RecordMessage('Стара Оніксія', 'Noxter-Forever', 'Player-1', 1700000010)
searchBox:SetText('оніксія')
searchBox._scripts.OnTextChanged(searchBox)
local clearsSearch = feed._clearCount
local countBeforeSearchMsg = #feed._messages
chat:RecordMessage('Не підходить під фільтр', 'Noxter-Forever', 'Player-1', 1700000011)
assert(#feed._messages == countBeforeSearchMsg and feed._clearCount == clearsSearch, 'non-matching message must not be added during active search')
assert(string.find(countLabel:GetText(), 'Показано 1 з 3', 1, true) ~= nil, 'countLabel must update total while shown stays 1')
chat:RecordMessage('Збір: Оніксія о 21:00', 'Veles-Forever', 'Player-2', 1700000012)
assert(#feed._messages == countBeforeSearchMsg + 1 and feed._clearCount == clearsSearch, 'matching message must append incrementally during active search')
assert(string.find(countLabel:GetText(), 'Показано 2 з 4', 1, true) ~= nil, 'countLabel must increment shown and total')
searchBox:SetText('')
searchBox._scripts.OnTextChanged(searchBox)
assert(string.find(countLabel:GetText(), 'Показано 4 з 4', 1, true) ~= nil, 'clearing search must restore full current history')

-- Copy after retention expiry without re-opening page excludes expired messages
_G._setTime(1700000000 + 8 * 86400)
copyBtn._scripts.OnClick(copyBtn)
assert(copyDlg.edit:GetText() == '', 'Copy must prune expired entries and not export stale lastVisible')

-- Shift-Click on player link: inserts name when compose is focused, calls SetItemRef (/who) when unfocused
local composeBox
for _, f in ipairs(_G._createdFrames) do
    if f._kind == 'EditBox' and f._scripts.OnEnterPressed ~= nil then composeBox = f end
end
assert(composeBox ~= nil, 'compose EditBox must exist')
local composeFocused = true
composeBox.HasFocus = function() return composeFocused end
composeBox.Insert = function(self, t) self._text = (self._text or '') .. t end
IsShiftKeyDown = function() return true end
local setItemRefCalled = nil
SetItemRef = function(lnk) setItemRefCalled = lnk end

feed._scripts.OnHyperlinkClick(feed, 'player:Astrent', '[Astrent]', 'LeftButton')
assert(composeBox:GetText() == 'Astrent', 'Shift-Click on player link with focused compose must insert player name')
assert(setItemRefCalled == nil, 'SetItemRef must not run when compose is focused')

composeFocused = false
feed._scripts.OnHyperlinkClick(feed, 'player:Astrent', '[Astrent]', 'LeftButton')
assert(setItemRefCalled == 'player:Astrent', 'Shift-Click on player link without focused input must call SetItemRef for /who info')
IsShiftKeyDown = nil
SetItemRef = nil

-- Scroll preservation on OnMessageAdded and pruned renderMessages when scrolled up
local scrollToBottomCount = 0
local restoredScrollOffset = nil
local isAtBottom = false
local currentScrollOffset = 5
feed.AtBottom = function() return isAtBottom end
feed.GetScrollOffset = function() return currentScrollOffset end
feed.SetScrollOffset = function(_, off) restoredScrollOffset = off end
feed.ScrollToBottom = function() scrollToBottomCount = scrollToBottomCount + 1 end

_G._setTime(1700000000)
OldKraken.GuildChat:OnMessageAdded({ a = 'Nox', m = 'while scrolled up', t = 1700000000 }, false)
assert(scrollToBottomCount == 0, 'OnMessageAdded must NOT ScrollToBottom when user is scrolled up')

currentScrollOffset = 7
OldKraken.GuildChat:OnMessageAdded({ a = 'Nox', m = 'pruned while scrolled up', t = 1700000001 }, true)
assert(scrollToBottomCount == 0 and restoredScrollOffset == 7, 'Pruned renderMessages must restore previous scroll offset when scrolled up')

isAtBottom = true
currentScrollOffset = 0
OldKraken.GuildChat:OnMessageAdded({ a = 'Nox', m = 'while at bottom', t = 1700000002 }, false)
assert(scrollToBottomCount == 1, 'OnMessageAdded must ScrollToBottom when user is at bottom')

-- Repeat click on an open ItemRefTooltip link closes the tooltip
local itemRefShown = false
local hidePanelCalls = 0
ItemRefTooltip = {
    IsShown = function() return itemRefShown end,
    Hide = function() itemRefShown = false end,
}
HideUIPanel = function(frame)
    if frame == ItemRefTooltip then
        hidePanelCalls = hidePanelCalls + 1
        itemRefShown = false
    end
end
SetItemRef = function() itemRefShown = true end

feed._scripts.OnHyperlinkClick(feed, 'item:12345', '[Sword]', 'LeftButton')
assert(itemRefShown == true, 'First click on item link must open ItemRefTooltip')
feed._scripts.OnHyperlinkClick(feed, 'item:12345', '[Sword]', 'LeftButton')
assert(itemRefShown == false and hidePanelCalls == 1, 'Repeat click on same open item link must close ItemRefTooltip')
feed._scripts.OnHyperlinkClick(feed, 'item:67890', '[Shield]', 'LeftButton')
assert(itemRefShown == true, 'Click on different item link must open ItemRefTooltip')
ItemRefTooltip = nil
HideUIPanel = nil
SetItemRef = nil

-- Auto-refresh GuildChat feed when GET_ITEM_INFO_RECEIVED resolves a pending item link
-- Mirrors real ItemLinkLocale:LocalizeMessage(text, true) returning nil, nil while uncached
local itemResolved = false
OldKraken.ItemLinkLocale = {
    LocalizeMessage = function(_, text, noRequest)
        assert(noRequest == true, 'GuildChat must pass noRequest=true to LocalizeMessage')
        if itemResolved then
            return string.gsub(text, '%[Skyfury Helm%]', '[Helm des Himmelszorns]'), nil
        end
        return nil, nil
    end
}
local chatEventFrame
for _, f in ipairs(_G._createdFrames) do
    if f._events and f._events.GET_ITEM_INFO_RECEIVED then chatEventFrame = f end
end
assert(chatEventFrame ~= nil, 'GuildChat eventFrame must register GET_ITEM_INFO_RECEIVED')
OldKraken.GuildChat:RecordMessage('Loot: |cff0070dd|Hitem:19019:0:0:0|h[Skyfury Helm]|h|r', 'Smetna')
assert(string.find(feed._messages[#feed._messages], 'Skyfury Helm', 1, true) ~= nil, 'Initial uncached item link shows original name')
local clearCountBefore = feed._clearCount
chatEventFrame._scripts.OnEvent(chatEventFrame, 'GET_ITEM_INFO_RECEIVED', 99999)
assert(feed._clearCount == clearCountBefore, 'Unrelated GET_ITEM_INFO_RECEIVED must not trigger re-render')
itemResolved = true
chatEventFrame._scripts.OnEvent(chatEventFrame, 'GET_ITEM_INFO_RECEIVED', 19019)
assert(feed._clearCount == clearCountBefore + 1, 'Pending GET_ITEM_INFO_RECEIVED must re-render GuildChat')
assert(string.find(feed._messages[#feed._messages], 'Helm des Himmelszorns', 1, true) ~= nil, 'Re-rendered GuildChat must display localized item name')
OldKraken.ItemLinkLocale = nil

-- Mixed message: cached item (via C_Item.GetItemInfo) + uncached item, plus coalescing and hidden-tab dirty refresh
local item2Cached = false
C_Item = {
    GetItemInfo = function(id)
        if id == 19020 then return 'Cached Blade' end
        if id == 19021 and item2Cached then return 'Localized Shield' end
        return nil
    end
}
OldKraken.ItemLinkLocale = {
    LocalizeMessage = function(_, text, noRequest)
        assert(noRequest == true, 'GuildChat must pass noRequest=true to LocalizeMessage')
        local out = string.gsub(text, '%[Old Blade%]', '[Cached Blade]')
        if item2Cached then
            out = string.gsub(out, '%[Uncached Shield%]', '[Localized Shield]')
        end
        if out == text then return nil, nil end
        return out, nil
    end
}
OldKraken.GuildChat:RecordMessage(
    'Mix: |cff0070dd|Hitem:19020:0:0:0|h[Old Blade]|h|r + |cff0070dd|Hitem:19021:0:0:0|h[Uncached Shield]|h|r',
    'Smetna'
)
assert(string.find(feed._messages[#feed._messages], 'Cached Blade', 1, true) ~= nil, 'Cached item in mixed message is localized immediately')
assert(string.find(feed._messages[#feed._messages], 'Uncached Shield', 1, true) ~= nil, 'Uncached item in mixed message keeps original name')
local mixClearBefore = feed._clearCount
chatEventFrame._scripts.OnEvent(chatEventFrame, 'GET_ITEM_INFO_RECEIVED', 19020)
assert(feed._clearCount == mixClearBefore, 'Already-cached item ID must not be tracked as pending')
item2Cached = true
chatEventFrame._scripts.OnEvent(chatEventFrame, 'GET_ITEM_INFO_RECEIVED', 19021)
assert(feed._clearCount == mixClearBefore + 1, 'Uncached item GET_ITEM_INFO_RECEIVED must re-render mixed message')
assert(string.find(feed._messages[#feed._messages], 'Localized Shield', 1, true) ~= nil, 'Re-rendered mixed message must show localized second item')

-- Coalescing multiple GET_ITEM_INFO_RECEIVED within 50ms via C_Timer.After
local scheduledTimers = {}
C_Timer = {
    After = function(delay, fn)
        table.insert(scheduledTimers, { delay = delay, fn = fn })
    end
}
local item3Cached = false
local item4Cached = false
GetItemInfo = function(id)
    if id == 19022 and item3Cached then return 'Item Three' end
    if id == 19023 and item4Cached then return 'Item Four' end
    return nil
end
C_Item = nil
OldKraken.ItemLinkLocale = {
    LocalizeMessage = function(_, text)
        local out = text
        if item3Cached then out = string.gsub(out, '%[Raw Three%]', '[Item Three]') end
        if item4Cached then out = string.gsub(out, '%[Raw Four%]', '[Item Four]') end
        if out == text then return nil, nil end
        return out, nil
    end
}
OldKraken.GuildChat:RecordMessage(
    'Pair: |cff0070dd|Hitem:19022:0:0:0|h[Raw Three]|h|r |cff0070dd|Hitem:19023:0:0:0|h[Raw Four]|h|r',
    'Smetna'
)
local coalesceClearBefore = feed._clearCount
item3Cached = true
item4Cached = true
chatEventFrame._scripts.OnEvent(chatEventFrame, 'GET_ITEM_INFO_RECEIVED', 19022)
chatEventFrame._scripts.OnEvent(chatEventFrame, 'GET_ITEM_INFO_RECEIVED', 19023)
assert(#scheduledTimers == 1 and scheduledTimers[1].delay == 0.05, 'Multiple GET_ITEM_INFO_RECEIVED must coalesce into one 50ms timer')
assert(feed._clearCount == coalesceClearBefore, 'Coalesced refresh must wait for timer callback')
scheduledTimers[1].fn()
assert(feed._clearCount == coalesceClearBefore + 1, 'Timer callback must perform single re-render')
assert(string.find(feed._messages[#feed._messages], 'Item Three', 1, true) ~= nil, 'Coalesced re-render updates first item')
assert(string.find(feed._messages[#feed._messages], 'Item Four', 1, true) ~= nil, 'Coalesced re-render updates second item')

-- Hidden tab sets dirty on GET_ITEM_INFO_RECEIVED and refreshes on OnShow
local item5Cached = false
GetItemInfo = function(id)
    if id == 19024 and item5Cached then return 'Item Five' end
    return nil
end
OldKraken.ItemLinkLocale = {
    LocalizeMessage = function(_, text)
        if item5Cached then return string.gsub(text, '%[Raw Five%]', '[Item Five]'), nil end
        return nil, nil
    end
}
OldKraken.GuildChat:RecordMessage('Hidden: |cff0070dd|Hitem:19024:0:0:0|h[Raw Five]|h|r', 'Smetna')
page:Hide()
local hiddenClearBefore = feed._clearCount
item5Cached = true
chatEventFrame._scripts.OnEvent(chatEventFrame, 'GET_ITEM_INFO_RECEIVED', 19024)
assert(feed._clearCount == hiddenClearBefore, 'Hidden tab must not re-render immediately on GET_ITEM_INFO_RECEIVED')
page:Show()
page._scripts.OnShow(page)
assert(feed._clearCount == hiddenClearBefore + 1, 'Showing dirty tab must re-render pending item update')
assert(string.find(feed._messages[#feed._messages], 'Item Five', 1, true) ~= nil, 'OnShow re-render must display localized item')

-- Hiding tab while coalescing timer is pending sets dirty and refreshes on OnShow
local timerWhileVisible = {}
C_Timer = {
    After = function(delay, fn)
        table.insert(timerWhileVisible, { delay = delay, fn = fn })
    end
}
local item6Cached = false
GetItemInfo = function(id)
    if id == 19025 and item6Cached then return 'Item Six' end
    return nil
end
OldKraken.ItemLinkLocale = {
    LocalizeMessage = function(_, text)
        if item6Cached then return string.gsub(text, '%[Raw Six%]', '[Item Six]'), nil end
        return nil, nil
    end
}
OldKraken.GuildChat:RecordMessage('HideMidTimer: |cff0070dd|Hitem:19025:0:0:0|h[Raw Six]|h|r', 'Smetna')
local midTimerClearBefore = feed._clearCount
item6Cached = true
chatEventFrame._scripts.OnEvent(chatEventFrame, 'GET_ITEM_INFO_RECEIVED', 19025)
assert(#timerWhileVisible == 1, 'Visible tab schedules 50ms timer on GET_ITEM_INFO_RECEIVED')
page:Hide()
timerWhileVisible[1].fn()
assert(feed._clearCount == midTimerClearBefore, 'Timer callback must not re-render if tab was hidden before firing')
page:Show()
page._scripts.OnShow(page)
assert(feed._clearCount == midTimerClearBefore + 1, 'OnShow must re-render after timer marked hidden tab dirty')
assert(string.find(feed._messages[#feed._messages], 'Item Six', 1, true) ~= nil, 'OnShow after mid-timer hide must display localized item')

C_Timer = nil
GetItemInfo = nil
C_Item = nil
OldKraken.ItemLinkLocale = nil

-- localizeItemLinks setting: toggle ON -> OFF -> ON, hidden dirty, and pendingItemIds cleanup
local localizeCalls = 0
local item19030Cached = false
local item19031Cached = false
GetItemInfo = function(id)
    if id == 19030 and item19030Cached then return 'Localized 19030' end
    if id == 19031 and item19031Cached then return 'Localized 19031' end
    return nil
end
OldKraken.ItemLinkLocale = {
    LocalizeMessage = function(_, msg, noReq)
        localizeCalls = localizeCalls + 1
        assert(noReq == true, 'GuildChat must pass noRequest=true')
        local out = msg
        out = string.gsub(out, '%[Оніксія%]', '[Onyxia]')
        if item19030Cached then out = string.gsub(out, '%[Orig 19030%]', '[Localized 19030]') end
        if item19031Cached then out = string.gsub(out, '%[Orig 19031%]', '[Localized 19031]') end
        if out ~= msg then return out end
        return nil
    end
}
_G._setGuild('Old Kraken')
chat:ClearHistory()
OldKraken.DB.settings.localizeItemLinks = true
page:Show()
chat:RecordMessage('Лінк |cffa335ee|Hitem:12345|h[Оніксія]|h|r тест', 'Veles-Forever', 'Player-2', 1700000000)
page._scripts.OnShow(page)
assert(string.find(feed._messages[#feed._messages], '[Onyxia]', 1, true) ~= nil, '1. enabled: feed must localize item link')

-- 2 & 3. Toggle ON -> OFF immediately updates visible page and preserves original in display, search, export
local callsBeforeOff = localizeCalls
local clearBeforeOff = feed._clearCount
OldKraken.DB.settings.localizeItemLinks = false
OldKraken:Fire('ITEM_LINK_LOCALE_SETTING')
assert(feed._clearCount == clearBeforeOff + 1, '3a. ON->OFF on visible page must re-render immediately')
assert(string.find(feed._messages[#feed._messages], '[Оніксія]', 1, true) ~= nil, '2a. disabled: feed must show original item name')
assert(localizeCalls == callsBeforeOff, '2b. disabled: LocalizeMessage must not be called on render')
local disOrigSearch = chat:GetEntries('оніксія')
local disLocSearch = chat:GetEntries('onyxia')
assert(#disOrigSearch == 1 and #disLocSearch == 0, '2c. disabled: search must match original name only')
assert(string.find(chat:FormatPlainText(disOrigSearch), '[Оніксія]', 1, true) ~= nil, '2d. disabled: plain export must use original name')
assert(localizeCalls == callsBeforeOff, '2e. disabled: LocalizeMessage must not be called on search/export')

-- Toggle OFF -> ON immediately updates visible page
local clearBeforeOn = feed._clearCount
OldKraken.DB.settings.localizeItemLinks = true
OldKraken:Fire('ITEM_LINK_LOCALE_SETTING')
assert(feed._clearCount == clearBeforeOn + 1, '3b. OFF->ON on visible page must re-render immediately')
assert(string.find(feed._messages[#feed._messages], '[Onyxia]', 1, true) ~= nil, '3c. OFF->ON must restore localized name in feed')

-- 4. Toggle while hidden sets dirty without premature render
page:Hide()
local clearWhileHidden = feed._clearCount
OldKraken.DB.settings.localizeItemLinks = false
OldKraken:Fire('ITEM_LINK_LOCALE_SETTING')
assert(feed._clearCount == clearWhileHidden, '4a. hidden page must not re-render on ITEM_LINK_LOCALE_SETTING')
page:Show()
page._scripts.OnShow(page)
assert(feed._clearCount == clearWhileHidden + 1, '4b. OnShow after hidden toggle must re-render dirty page')
assert(string.find(feed._messages[#feed._messages], '[Оніксія]', 1, true) ~= nil, '4c. OnShow after hidden OFF toggle must show original name')

-- 5. Disabling clears stale pendingItemIds and stops tracking new ones
OldKraken.DB.settings.localizeItemLinks = true
OldKraken:Fire('ITEM_LINK_LOCALE_SETTING')
chat:RecordMessage('Pending |cffa335ee|Hitem:19030|h[Orig 19030]|h|r', 'Veles-Forever', 'Player-2', 1700000001)
OldKraken.DB.settings.localizeItemLinks = false
OldKraken:Fire('ITEM_LINK_LOCALE_SETTING')
item19030Cached = true
local clearBeforeStale = feed._clearCount
chatEventFrame._scripts.OnEvent(chatEventFrame, 'GET_ITEM_INFO_RECEIVED', 19030)
assert(feed._clearCount == clearBeforeStale, '5a. stale pendingItemIds must be cleared when localization is disabled')

chat:RecordMessage('Disabled pending |cffa335ee|Hitem:19031|h[Orig 19031]|h|r', 'Veles-Forever', 'Player-2', 1700000002)
item19031Cached = true
local clearBeforeDisabledItem = feed._clearCount
chatEventFrame._scripts.OnEvent(chatEventFrame, 'GET_ITEM_INFO_RECEIVED', 19031)
assert(feed._clearCount == clearBeforeDisabledItem, '5b. disabled localization must not track new pendingItemIds')

GetItemInfo = nil
OldKraken.ItemLinkLocale = nil
OldKraken.DB.settings.localizeItemLinks = true

-- Quest async refresh, negative QUEST_DATA_LOAD_RESULT, and item/quest numeric ID isolation in GuildChat
local quest19040Cached = false
local item19040Cached = false
GetItemInfo = function(id)
    if id == 19040 and item19040Cached then return 'Localized Item 19040' end
    return nil
end
C_QuestLog = {
    GetTitleForQuestID = function(id)
        if id == 19040 and quest19040Cached then return 'Localized Quest 19040' end
        return nil
    end,
}
OldKraken.ItemLinkLocale = {
    LocalizeMessage = function(_, msg, noReq)
        assert(noReq == true, 'GuildChat must pass noRequest=true')
        local out = msg
        if item19040Cached then out = string.gsub(out, '%[Orig Item 19040%]', '[Localized Item 19040]') end
        if quest19040Cached then out = string.gsub(out, '%[Orig Quest 19040%]', '[Localized Quest 19040]') end
        out = string.gsub(out, '%[Orig Spell%]', '[Localized Spell]')
        out = string.gsub(out, '%[Orig Enchant%]', '[Localized Enchant]')
        if out ~= msg then return out, nil end
        return nil, nil
    end
}
assert(chatEventFrame._events.QUEST_DATA_LOAD_RESULT == true, 'GuildChat eventFrame must register QUEST_DATA_LOAD_RESULT')
chat:RecordMessage('Mixed: |Hitem:19040:0:0:0|h[Orig Item 19040]|h |Hquest:19040:0|h[Orig Quest 19040]|h |Hspell:133:0|h[Orig Spell]|h |Henchant:1229432|h[Orig Enchant]|h', 'Smetna')
assert(string.find(feed._messages[#feed._messages], 'Localized Spell', 1, true) ~= nil, 'Spell link localized immediately in GuildChat')
assert(string.find(feed._messages[#feed._messages], 'Localized Enchant', 1, true) ~= nil, 'Enchant link localized immediately in GuildChat')

-- Item event with same numeric ID 19040 must not clear pending quest:19040
local clearBeforeItem = feed._clearCount
item19040Cached = true
chatEventFrame._scripts.OnEvent(chatEventFrame, 'GET_ITEM_INFO_RECEIVED', 19040, true)
assert(feed._clearCount == clearBeforeItem + 1, 'Item 19040 event re-renders item')
assert(string.find(feed._messages[#feed._messages], 'Localized Item 19040', 1, true) ~= nil)
assert(string.find(feed._messages[#feed._messages], 'Orig Quest 19040', 1, true) ~= nil)

-- Quest positive event refreshes quest:19040
quest19040Cached = true
local clearBeforeQuest = feed._clearCount
chatEventFrame._scripts.OnEvent(chatEventFrame, 'QUEST_DATA_LOAD_RESULT', 19040, true)
assert(feed._clearCount == clearBeforeQuest + 1, 'Quest 19040 event re-renders quest')
assert(string.find(feed._messages[#feed._messages], 'Localized Quest 19040', 1, true) ~= nil)

-- Negative QUEST_DATA_LOAD_RESULT clears pending without re-render
quest19040Cached = false
chat:RecordMessage('FailedQuest: |Hquest:19041:0|h[Orig Quest 19041]|h', 'Smetna')
local clearBeforeNeg = feed._clearCount
chatEventFrame._scripts.OnEvent(chatEventFrame, 'QUEST_DATA_LOAD_RESULT', 19041, false)
assert(feed._clearCount == clearBeforeNeg, 'Negative QUEST_DATA_LOAD_RESULT must not trigger re-render')
chatEventFrame._scripts.OnEvent(chatEventFrame, 'QUEST_DATA_LOAD_RESULT', 19041, true)
assert(feed._clearCount == clearBeforeNeg, 'Cleared pending quest must not trigger late re-render')

GetItemInfo = nil
C_QuestLog = nil
OldKraken.ItemLinkLocale = nil
OldKraken.DB.settings.localizeItemLinks = true

-- ChatLayoutSwitcher hooks both searchBox and compose on page creation
local hookedBoxes = {}
OldKraken.ChatLayoutSwitcher = { HookEditBox = function(_, box) table.insert(hookedBoxes, box) end }
local page2 = _G._registeredPages.chat.create(UIParent)
assert(page2 ~= nil and #hookedBoxes == 2, 'ChatLayoutSwitcher:HookEditBox must be called for searchBox and compose')

-- Secret chat-event strings must be rejected before any string comparison or storage.
local secretText = 'SECRET_GUILD_TEXT'
local secretSender = 'SECRET_GUILD_SENDER'
local secretSenderByAccess = 'SECRET_GUILD_SENDER_ACCESS'
local entriesBefore = select(2, OldKraken.GuildChat:GetEntries())
function issecretvalue(value)
    return value == secretText or value == secretSender
end
assert(OldKraken.GuildChat:RecordMessage(secretText, 'Noxter-Forever', nil, 1700000000) == false)
assert(OldKraken.GuildChat:RecordMessage('normal text', secretSender, nil, 1700000000) == false)
issecretvalue = nil
function canaccessvalue(value)
    return value ~= secretText and value ~= secretSenderByAccess
end
assert(OldKraken.GuildChat:RecordMessage(secretText, 'Noxter-Forever', nil, 1700000000) == false)
assert(OldKraken.GuildChat:RecordMessage('normal text', secretSenderByAccess, nil, 1700000000) == false)
canaccessvalue = nil

-- Secret-value predicates may reject tainted calls themselves; fail closed on that too.
local throwingText = 'THROWING_GUILD_TEXT'
local throwingSender = 'THROWING_GUILD_SENDER'
function issecretvalue(value) error('issecretvalue rejected secret value') end
assert(OldKraken.GuildChat:RecordMessage(throwingText, 'Noxter-Forever', nil, 1700000000) == false)
assert(OldKraken.GuildChat:RecordMessage('normal text', throwingSender, nil, 1700000000) == false)
issecretvalue = nil
function canaccessvalue(value) error('canaccessvalue rejected secret value') end
assert(OldKraken.GuildChat:RecordMessage(throwingText, 'Noxter-Forever', nil, 1700000000) == false)
assert(OldKraken.GuildChat:RecordMessage('normal text', throwingSender, nil, 1700000000) == false)
canaccessvalue = nil
assert(select(2, OldKraken.GuildChat:GetEntries()) == entriesBefore, 'secret values must not be recorded')

-- Character level prefix ([lvl:Name]) with Hplayer link preservation, nil fallback, and GUILD_ROSTER_UPDATE refresh
local currentLevel = 59
GetGuildRosterInfo = function(i)
    _G._rosterScans = _G._rosterScans + 1
    if i == 1 then return 'Noxter-Forever', nil, nil, currentLevel, nil, nil, nil, nil, true, nil, 'WARRIOR' end
    return 'Veles-Forever', nil, nil, nil, nil, nil, nil, nil, false, nil, 'MAGE'
end
OldKraken.GuildChat:ClearHistory()
page2:Show()
if page2._scripts and page2._scripts.OnShow then page2._scripts.OnShow(page2) end
local levelFeed
for i = #_G._createdFrames, 1, -1 do
    if _G._createdFrames[i]._kind == 'ScrollingMessageFrame' then
        levelFeed = _G._createdFrames[i]
        break
    end
end
assert(levelFeed ~= nil)
eventFrame._scripts.OnEvent(eventFrame, 'GUILD_ROSTER_UPDATE')
_G._rosterScans = 0
assert(OldKraken.GuildChat:RecordMessage('Перше повідомлення', 'Noxter-Forever', 'Player-1', 1700000100))
local scans1 = _G._rosterScans
assert(scans1 > 0)
assert(OldKraken.GuildChat:RecordMessage('Друге повідомлення', 'Noxter-Forever', 'Player-1', 1700000101))
assert(_G._rosterScans == scans1, 'levelCache must avoid repeated roster scans for same author')
assert(OldKraken.GuildChat:RecordMessage('Без рівня', 'Veles-Forever', 'Player-2', 1700000102))

local msg1 = levelFeed._messages[#levelFeed._messages - 2]
local msg3 = levelFeed._messages[#levelFeed._messages]
assert(msg1:find('|cffc2baa8[59]|r  ', 1, true), 'expected parchment [59] badge, got ' .. tostring(msg1))
assert(msg1:find('|Hplayer:Noxter|h[Noxter]|h:', 1, true), 'expected Hplayer:Noxter link, got ' .. tostring(msg1))
assert(msg3:find('|Hplayer:Veles|h[Veles]|h:', 1, true), 'nil level must fall back to [Veles], got ' .. tostring(msg3))

currentLevel = 60
eventFrame._scripts.OnEvent(eventFrame, 'GUILD_ROSTER_UPDATE')
assert(OldKraken.GuildChat:RecordMessage('Апнув 60', 'Noxter-Forever', 'Player-1', 1700000103))
local msg4 = levelFeed._messages[#levelFeed._messages]
assert(msg4:find('|cffc2baa8[60]|r  ', 1, true) and msg4:find('|Hplayer:Noxter|h[Noxter]|h:', 1, true), 'GUILD_ROSTER_UPDATE must refresh levelCache to 60')
assert(msg1:find('|cffc2baa8[59]|r  ', 1, true), 'historical snapshot entry must keep its recorded level 59')

-- Secret numeric level from GetGuildRosterInfo must fail closed without Lua comparison errors
local origRosterInfo = GetGuildRosterInfo
GetGuildRosterInfo = function(i)
    if i == 1 then return 'Noxter-Forever', nil, nil, 777, nil, nil, nil, nil, true, nil, 'WARRIOR' end
    return origRosterInfo(i)
end
function issecretvalue(value) return value == 777 end
eventFrame._scripts.OnEvent(eventFrame, 'GUILD_ROSTER_UPDATE')
assert(OldKraken.GuildChat:RecordMessage('Секретний рівень', 'Noxter-Forever', 'Player-1', 1700000104))
issecretvalue = nil
GetGuildRosterInfo = origRosterInfo
local msg5 = levelFeed._messages[#levelFeed._messages]
assert(msg5:find('|Hplayer:Noxter|h[Noxter]|h:', 1, true), 'secret numeric level must be ignored safely')

-- Out-of-range level (> 60 for WoW Forever 1.60.1) must be rejected
GetGuildRosterInfo = function(i)
    if i == 1 then return 'Noxter-Forever', nil, nil, 61, nil, nil, nil, nil, true, nil, 'WARRIOR' end
    return origRosterInfo(i)
end
eventFrame._scripts.OnEvent(eventFrame, 'GUILD_ROSTER_UPDATE')
assert(OldKraken.GuildChat:RecordMessage('Рівень вище 60', 'Noxter-Forever', 'Player-1', 1700000105))
GetGuildRosterInfo = origRosterInfo
local msg6 = levelFeed._messages[#levelFeed._messages]
assert(msg6:find('|Hplayer:Noxter|h[Noxter]|h:', 1, true), 'level 61 must not be displayed')
local entries6 = OldKraken.GuildChat:GetEntries()
assert(entries6[#entries6].l == nil, 'level 61 must not be stored in history')

-- GuildChat enforces 255 UTF-8 byte cap safely without breaking UTF-8 or reversing chunks
local sentCalls = {}
local origSendChat = SendChatMessage
SendChatMessage = function(msg, chatType)
    sentCalls[#sentCalls + 1] = {msg = msg, chatType = chatType}
end
local okMsg = string.rep('а', 127) -- 254 UTF-8 bytes
assert(OldKraken.GuildChat:SendMessage(okMsg), '254-byte message must succeed')
assert(#sentCalls == 1 and sentCalls[1].msg == okMsg)

sentCalls = {}
local overMsg = string.rep('Привіт ', 30) -- > 255 UTF-8 bytes
assert(not OldKraken.GuildChat:SendMessage(overMsg), 'message > 255 bytes must fail closed')
assert(#sentCalls == 0, 'oversized message must not send')

SendChatMessage = origSendChat

-- Shift+Click link insertion via ChatFrameUtil.InsertLink and ChatEdit_InsertLink
OldKraken.UIStyle.Colors = { mutedText = { 0.65, 0.70, 0.78, 1 } }
local utilCalls = {}
local editCalls = {}
ChatFrameUtil = {
    InsertLink = function(...)
        utilCalls[#utilCalls + 1] = { n = select('#', ...), ... }
        return 'util-ret', 42
    end,
}
ChatEdit_InsertLink = function(...)
    editCalls[#editCalls + 1] = { n = select('#', ...), ... }
    return 'edit-ret', 99
end

local linkPage = _G._registeredPages.chat.create(UIParent)
linkPage:Show()

local composeBox, byteCounter
for i = #_G._createdFrames, 1, -1 do
    local f = _G._createdFrames[i]
    if f._parent == linkPage then
        if f._kind == 'EditBox' and not composeBox then
            composeBox = f
        elseif f._kind == 'FontString' and f._text == '0 / 255' and not byteCounter then
            byteCounter = f
        end
    end
end
assert(composeBox ~= nil, 'compose EditBox must exist')
assert(byteCounter ~= nil, 'byteCounter FontString must exist')

local composeFocused = false
function composeBox:HasFocus() return composeFocused end
function composeBox:Insert(txt)
    self._text = (self._text or '') .. txt
end
function byteCounter:SetTextColor(r, g, b, a)
    self._color = { r, g, b, a }
end

local itemLink = '|cffa335ee|Hitem:19019::::::::60:::::|h[Thunderfury]|h|r'
local spellLink = '|cff71d5ff|Hspell:1494|h[Track Humanoids]|h|r'
local enchantLink = '|cffffd000|Henchant:2149|h[Leatherworking: Light Leather]|h|r'
local questLink = '|cffffff00|Hquest:1234:15|h[Lost Shipping Crate]|h|r'

-- 1) Active compose receives full link payloads via ChatFrameUtil.InsertLink without calling orig
composeFocused = true
local r1 = ChatFrameUtil.InsertLink(itemLink)
assert(r1 == true, 'ChatFrameUtil.InsertLink must return true when compose is active')
assert(#utilCalls == 0, 'orig ChatFrameUtil.InsertLink must not be called when compose is active')
assert(composeBox:GetText() == itemLink, 'item link must be inserted in full')
assert(byteCounter:GetText() == (#itemLink .. ' / 255'), 'byteCounter must update after link insertion')

-- Method-style call ChatFrameUtil:InsertLink(link) also works
composeBox:SetText('')
local r1b = ChatFrameUtil:InsertLink(spellLink)
assert(r1b == true and composeBox:GetText() == spellLink and #utilCalls == 0)

-- Enchant & quest links
composeBox:SetText('')
assert(ChatFrameUtil.InsertLink(enchantLink) == true and composeBox:GetText() == enchantLink)
composeBox:SetText('')
assert(ChatFrameUtil.InsertLink(questLink) == true and composeBox:GetText() == questLink)

-- 2) ChatEdit_InsertLink fallback/compat route also works when compose is active
composeBox:SetText('')
local r2 = ChatEdit_InsertLink(itemLink)
assert(r2 == true, 'ChatEdit_InsertLink must return true when compose is active')
assert(#editCalls == 0, 'orig ChatEdit_InsertLink must not be called when compose is active')
assert(composeBox:GetText() == itemLink)

-- 3) Unfocused compose delegates to original functions with exact args and return values
composeFocused = false
composeBox:SetText('keep')
local u1, u2 = ChatFrameUtil.InsertLink(itemLink, 'extra-u', nil, 'tail')
assert(u1 == 'util-ret' and u2 == 42, 'unfocused ChatFrameUtil.InsertLink must preserve return values')
assert(#utilCalls == 1 and utilCalls[1].n == 4 and utilCalls[1][1] == itemLink and utilCalls[1][2] == 'extra-u' and utilCalls[1][4] == 'tail')
local e1, e2 = ChatEdit_InsertLink(spellLink, 'extra-e')
assert(e1 == 'edit-ret' and e2 == 99, 'unfocused ChatEdit_InsertLink must preserve return values')
assert(#editCalls == 1 and editCalls[1].n == 2 and editCalls[1][1] == spellLink and editCalls[1][2] == 'extra-e')
assert(composeBox:GetText() == 'keep', 'unfocused compose must remain untouched')

-- 4) Hidden page or hidden compose delegates even if HasFocus() returns true
composeFocused = true
linkPage:Hide()
local h1, h2 = ChatFrameUtil.InsertLink(itemLink)
assert(h1 == 'util-ret' and h2 == 42 and #utilCalls == 2 and composeBox:GetText() == 'keep')
linkPage:Show()
composeBox:Hide()
local h3, h4 = ChatEdit_InsertLink(spellLink)
assert(h3 == 'edit-ret' and h4 == 99 and #editCalls == 2 and composeBox:GetText() == 'keep')
composeBox:Show()

-- 5) 255-byte overflow does NOT partially insert link, shows red limit counter, and recovers
local prefix = string.rep('a', 225)
composeBox:SetText(prefix)
if composeBox._scripts.OnTextChanged then composeBox._scripts.OnTextChanged(composeBox) end
assert(byteCounter:GetText() == '225 / 255')
assert(byteCounter._color and byteCounter._color[1] == 0.95 and byteCounter._color[2] == 0.78, '225 bytes must be amber')

local overRes = ChatFrameUtil.InsertLink(itemLink)
assert(overRes == true, 'overflow rejection in active compose must still return true to suppress StackSplitFrame')
assert(#utilCalls == 2, 'overflow rejection must not delegate to orig ChatFrameUtil.InsertLink')
assert(composeBox:GetText() == prefix, 'overflow must not partially insert hyperlink')
assert(byteCounter:GetText() == '225 / 255 (ліміт)', 'byteCounter must show localized limit warning')
assert(byteCounter._color and byteCounter._color[1] == 0.95 and byteCounter._color[2] == 0.35, 'limit warning must be red')

-- Recovery on OnEditFocusLost and OnTextChanged
if composeBox._scripts.OnEditFocusLost then composeBox._scripts.OnEditFocusLost(composeBox) end
assert(byteCounter:GetText() == '225 / 255', 'OnEditFocusLost must restore byteCounter')
assert(byteCounter._color and byteCounter._color[1] == 0.95 and byteCounter._color[2] == 0.78, 'restored 225 bytes must be amber')

composeBox:SetText('ok')
if composeBox._scripts.OnTextChanged then composeBox._scripts.OnTextChanged(composeBox) end
assert(byteCounter:GetText() == '2 / 255', 'OnTextChanged must restore byteCounter')
assert(byteCounter._color and byteCounter._color[1] == 0.65, 'restored <220 bytes must be mutedText')

-- 6) Internal feed OnHyperlinkClick reuses 255-byte-safe compose insertion
local linkFeed
for i = #_G._createdFrames, 1, -1 do
    if _G._createdFrames[i]._kind == 'ScrollingMessageFrame' then
        linkFeed = _G._createdFrames[i]
        break
    end
end
assert(linkFeed ~= nil)
IsShiftKeyDown = function() return true end
composeFocused = true
composeBox:SetText('hi ')
linkFeed._scripts.OnHyperlinkClick(linkFeed, 'item:19019', itemLink, 'LeftButton')
assert(composeBox:GetText() == ('hi ' .. itemLink), 'feed Shift+Click must insert link into active compose')
composeBox:SetText(prefix)
linkFeed._scripts.OnHyperlinkClick(linkFeed, 'item:19019', itemLink, 'LeftButton')
assert(composeBox:GetText() == prefix, 'feed Shift+Click must also respect 255-byte limit')
IsShiftKeyDown = function() return false end

-- 7) Personal Guild Mention Highlighting
local origUnitName = UnitName
local origNumMembers = GetNumGuildMembers
local origRosterInfo2 = GetGuildRosterInfo
local origRosterEventFrame
for _, f in ipairs(_G._createdFrames) do
    if f._events and f._events.GUILD_ROSTER_UPDATE then origRosterEventFrame = f; break end
end

local function fireRosterUpdate()
    if origRosterEventFrame and origRosterEventFrame._scripts and origRosterEventFrame._scripts.OnEvent then
        origRosterEventFrame._scripts.OnEvent(origRosterEventFrame, 'GUILD_ROSTER_UPDATE')
    end
end

UnitName = function(unit)
    if unit == 'player' then return 'Noxter', 'Moon' end
    return nil
end
GetNumGuildMembers = function() return 3, 2 end
GetGuildRosterInfo = function(i)
    if i == 1 then return 'Noxter Moon-Forever', nil, nil, 60, nil, nil, nil, nil, true, nil, 'WARRIOR' end
    if i == 2 then return 'Noxter Sun-Forever', nil, nil, 60, nil, nil, nil, nil, true, nil, 'PALADIN' end
    return 'Veles-Forever', nil, nil, 60, nil, nil, nil, nil, true, nil, 'MAGE'
end
fireRosterUpdate()

local mentionBaseTime = GetServerTime()
chat:ClearHistory()
chat:RecordMessage('Привіт, noxter!', 'Veles-Forever', 'Player-2', mentionBaseTime + 10)
chat:RecordMessage('Гайда, Noxter Moon у данж', 'Veles-Forever', 'Player-2', mentionBaseTime + 11)
chat:RecordMessage('Лінк |cffa335ee|Hitem:12345|h[Меч]|h|r для Noxter', 'Veles-Forever', 'Player-2', mentionBaseTime + 12)
chat:RecordMessage('Noxterity не твінк', 'Veles-Forever', 'Player-2', mentionBaseTime + 13)
chat:RecordMessage('Noxterу привіт', 'Veles-Forever', 'Player-2', mentionBaseTime + 14)
chat:RecordMessage('Moon тут?', 'Veles-Forever', 'Player-2', mentionBaseTime + 15)
chat:RecordMessage('Привіт, Noxter Sun!', 'Veles-Forever', 'Player-2', mentionBaseTime + 16)
chat:RecordMessage('Noxter Sun і Noxter, го!', 'Veles-Forever', 'Player-2', mentionBaseTime + 17)
chat:RecordMessage('Я сам собі Noxter пишу', 'Noxter Moon-Forever', 'Player-1', mentionBaseTime + 18)
local embeddedMentionLink = '|cffa335ee|Hitem:12345|h[Noxter Blade]|h|r'
local embeddedMentionTexture = '|TInterface\\Icons\\INV_Misc_QuestionMark:16|t'
chat:RecordMessage('До ' .. embeddedMentionLink .. ' після Noxter ' .. embeddedMentionTexture, 'Veles-Forever', 'Player-2', mentionBaseTime + 19)

chat:MarkDirty()
local function lastMessages(n)
    local out = {}
    for i = #linkFeed._messages - n + 1, #linkFeed._messages do
        table.insert(out, linkFeed._messages[i])
    end
    return out
end
local m = lastMessages(10)
assert(string.find(m[1], '|cffffd966Привіт, |cff5ef2e4noxter|r|cffffd966!|r', 1, true) ~= nil, 'first-name mention must be highlighted case-insensitively')
assert(string.find(m[2], '|cffffd966Гайда, |cff5ef2e4Noxter Moon|r|cffffd966 у данж|r', 1, true) ~= nil, 'full-name mention must be highlighted')
assert(string.find(m[3], '|cffffd966Лінк |cffa335ee|Hitem:12345|h[Меч]|h|r|cffffd966 для |cff5ef2e4Noxter|r|cffffd966|r', 1, true) ~= nil, 'item link color must be preserved and highlight restored after |r')
assert(string.find(m[4], '|cffffd966', 1, true) == nil, 'substring inside Noxterity must not highlight')
assert(string.find(m[5], '|cffffd966', 1, true) == nil, 'Latin+Cyrillic suffix Noxterу must not highlight')
assert(string.find(m[6], '|cffffd966', 1, true) == nil, 'second name Moon alone must not highlight')
assert(string.find(m[7], '|cffffd966', 1, true) == nil, 'mention of another guild member Noxter Sun must not highlight for Noxter Moon')
assert(string.find(m[8], '|cffffd966Noxter Sun і |cff5ef2e4Noxter|r|cffffd966, го!|r', 1, true) ~= nil, 'message mentioning both Noxter Sun and standalone Noxter must highlight only Noxter')
assert(string.find(m[9], '|cffffd966', 1, true) == nil, 'own message must not highlight')
assert(string.find(m[10], embeddedMentionLink, 1, true) ~= nil, 'WoW item link after plain text must remain byte-for-byte unchanged')
assert(string.find(m[10], '|cffffd966 після |cff5ef2e4Noxter|r|cffffd966 ', 1, true) ~= nil, 'mention after a link must still be highlighted')
assert(string.find(m[10], embeddedMentionTexture, 1, true) ~= nil, 'texture escape after plain text must remain unchanged')
assert(string.find(m[10], '|cff5ef2e4Noxter Blade', 1, true) == nil, 'mention text inside item-link display name must not be highlighted')

-- Raw stored message must remain untouched (local-only highlight)
local rawEntries = chat:GetEntries()
assert(rawEntries[1].m == 'Привіт, noxter!', 'stored entry.m must not be mutated by mention highlight')

-- Cyrillic character name + Cyrillic word-boundary check
UnitName = function(unit)
    if unit == 'player' then return 'Богдан' end
    return nil
end
chat:ClearHistory()
chat:RecordMessage('богдан, го в рейд', 'Veles-Forever', 'Player-2', mentionBaseTime + 20)
chat:RecordMessage('богдану вже дали лут', 'Veles-Forever', 'Player-2', mentionBaseTime + 21)
chat:MarkDirty()
local cm = lastMessages(2)
assert(string.find(cm[1], '|cffffd966|cff5ef2e4богдан|r|cffffd966, го в рейд|r', 1, true) ~= nil, 'Cyrillic mention must highlight case-insensitively')
assert(string.find(cm[2], '|cffffd966', 1, true) == nil, 'Cyrillic inflected word богдану must not highlight')

-- UTF-8 word boundaries across scripts and Unicode punctuation/symbols.
UnitName = function(unit)
    if unit == 'player' then return 'Noxter', 'Moon' end
    return nil
end
chat:ClearHistory()
chat:RecordMessage('αNoxter is prefixed by a Greek letter', 'Veles-Forever', 'Player-2', mentionBaseTime + 30)
chat:RecordMessage('Noxterα has a Greek-letter suffix', 'Veles-Forever', 'Player-2', mentionBaseTime + 31)
chat:RecordMessage('NoxterԱ has an Armenian-letter suffix', 'Veles-Forever', 'Player-2', mentionBaseTime + 32)
chat:RecordMessage('Noxter; is followed by Greek punctuation', 'Veles-Forever', 'Player-2', mentionBaseTime + 33)
chat:RecordMessage('Noxter— is followed by an em dash', 'Veles-Forever', 'Player-2', mentionBaseTime + 34)
chat:RecordMessage('Noxter🙂 is followed by an emoji', 'Veles-Forever', 'Player-2', mentionBaseTime + 35)
chat:RecordMessage('Noxter' .. string.char(208) .. ' is followed by malformed UTF-8', 'Veles-Forever', 'Player-2', mentionBaseTime + 36)
chat:RecordMessage(string.char(208) .. 'Noxter has malformed UTF-8 before it', 'Veles-Forever', 'Player-2', mentionBaseTime + 37)
chat:MarkDirty()
local um = lastMessages(8)
assert(string.find(um[1], '|cffffd966', 1, true) == nil, 'Greek letter before the name must prevent a word boundary')
assert(string.find(um[2], '|cffffd966', 1, true) == nil, 'Greek letter after the name must prevent a word boundary')
assert(string.find(um[3], '|cffffd966', 1, true) == nil, 'Armenian letter after the name must prevent a word boundary')
assert(string.find(um[4], '|cffffd966|cff5ef2e4Noxter|r|cffffd966; is followed by Greek punctuation|r', 1, true) ~= nil, 'Unicode punctuation must create a word boundary')
assert(string.find(um[5], '|cffffd966|cff5ef2e4Noxter|r|cffffd966— is followed by an em dash|r', 1, true) ~= nil, 'supplemental punctuation must create a word boundary')
assert(string.find(um[6], '|cffffd966|cff5ef2e4Noxter|r|cffffd966🙂 is followed by an emoji|r', 1, true) ~= nil, 'emoji must create a word boundary')
assert(string.find(um[7], '|cffffd966', 1, true) == nil, 'malformed UTF-8 after the name must fail closed')
assert(string.find(um[8], '|cffffd966', 1, true) == nil, 'malformed UTF-8 before the name must fail closed')

-- F6: Mention text appearing ONLY inside a WoW hyperlink visible label must NOT trigger mention highlighting;
-- mention outside the hyperlink alongside the hyperlink MUST trigger highlighting.
chat:ClearHistory()
chat:RecordMessage('Дивись |cffa335ee|Hitem:99999|h[Меч Noxter]|h|r впав', 'Veles-Forever', 'Player-2', mentionBaseTime + 40)
chat:RecordMessage('Noxter, дивись |cffa335ee|Hitem:99999|h[Меч Noxter]|h|r впав', 'Veles-Forever', 'Player-2', mentionBaseTime + 41)
chat:MarkDirty()
local lm = lastMessages(2)
assert(string.find(lm[1], '|cffffd966', 1, true) == nil, 'mention only inside hyperlink label must not trigger highlight')
assert(string.find(lm[2], '|cffffd966|cff5ef2e4Noxter|r|cffffd966, дивись |cffa335ee|Hitem:99999|h[Меч Noxter]|h|r|cffffd966 впав|r', 1, true) ~= nil,
    'mention outside hyperlink alongside hyperlink must highlight only outside text')

UnitName = origUnitName
GetNumGuildMembers = origNumMembers
GetGuildRosterInfo = origRosterInfo2
fireRosterUpdate()
''')

print('GuildChat checks passed')
