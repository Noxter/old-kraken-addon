local T = OldKraken.Translate or function(text) return text end
local function chatInfo(msg)
    if OldKraken.Print then OldKraken:Print(msg) else print('|cff2ec4b6Old Kraken|r: ' .. tostring(msg or ''):gsub('^|c%x%x%x%x%x%x%x%xOld Kraken|r:%s*', ''):gsub('^Old Kraken:%s*', '')) end
end
local function chatError(msg)
    if OldKraken.PrintError then OldKraken:PrintError(msg) else print('|cffff5555Old Kraken|r: ' .. tostring(msg or ''):gsub('^|c%x%x%x%x%x%x%x%xOld Kraken|r:%s*', ''):gsub('^Old Kraken:%s*', '')) end
end
-- Guild-only event calendar. The event owner is authoritative for signups.
local Events = {}
OldKraken.GuildEvents = Events
local comm, codec = OldKraken.Communication, OldKraken.GroupFinder
local function memberSpecText(name)
    local transport = OldKraken.Communication
    local spec = name and transport and transport.GetRosterSpec and transport:GetRosterSpec(name)
    if spec and not (type(issecretvalue) == 'function' and issecretvalue(spec.name)) and type(spec.name) == 'string' and spec.name ~= '' then
        return OldKraken.LocalizeSpecName and OldKraken.LocalizeSpecName(spec.name) or spec.name
    end
end
local kinds = {raid='Рейд', dungeon='Підземелля', pvp='PvP', guild='Збір гільдії'}
local roles = {tank='Танк', healer='Лікар', dps='DPS', flex='Учасник'}
local statuses = {pending='Очікує', accepted='Прийнято', reserve='Резерв', rejected='Відхилено'}
local roleColors = {tank='ff66b3ff', healer='ff69dc8c', dps='ffff7a6e', flex='ffffd06a'}
local statusColors = {pending='ffffc36b', accepted='ff69dc8c', reserve='ff66b3ff', rejected='ffff7a6e'}
local statusCode = {pending='P',accepted='A',reserve='R',rejected='D'}
local codeStatus = {P='pending',A='accepted',R='reserve',D='rejected'}
local attCode = {going='G', maybe='M', late='L'}
local codeAtt = {G=nil, M='maybe', L='late'}
local function trimNote(s)
    if type(s) ~= 'string' then return '' end
    if type(issecretvalue) == 'function' and issecretvalue(s) then return '' end
    s = s:match('^%s*(.-)%s*$') or ''
    if s == '' or s:find('[%z\1-\31\127]') then return '' end
    if #s <= 40 then return s end
    local cut = 40
    local nextByte = s:byte(cut + 1)
    if nextByte and nextByte >= 128 and nextByte <= 191 then
        while cut > 0 and s:byte(cut) >= 128 and s:byte(cut) <= 191 do cut = cut - 1 end
        if cut > 0 and s:byte(cut) >= 192 then cut = cut - 1 end
    end
    return s:sub(1, cut):match('^(.-)%s*$') or ''
end
local active, identity, profile, storage = false, nil, nil, nil
local events, directEvents, relayEvents, dirty, intents, newDirty, relayDirty, astDirty, metaDirty, pendingMeta = {}, {}, {}, {}, {}, {}, {}, {}, {}, {}
local MAX_PENDING_META = 100
local PENDING_META_TTL = 600
local sequence, lastQuery, nextRetry, lastUiQuery = 0, 0, 0, -30
local assistantSeen = {}
local actSession = tostring(type(GetServerTime) == 'function' and GetServerTime() or 0) .. '-' .. tostring(math.random(100000, 999999))
local actSeq = 0
local actRate = {}
local relayStats = {invalid_payload=0, rejected_relay_cancelled=0, rejected_relay_sender=0, rejected_relay_mismatch=0, rejected_relay_stale=0, rejected_relay_equivocation=0, rejected_direct_stale=0, rejected_direct_equivocation=0, rejected_capacity=0}
local window, selected, rows, currentRole, currentKind = nil, nil, {}, 'dps', 'raid'
local refresh
local page = 1
local EVENTS_PER_PAGE = 4
local catalog = OldKraken.ActivityCatalog
local activityLabels = {['']='Не вибрано'}
StaticPopupDialogs.OLDKRAKEN_EVENT_DELETE={
    text='Видалити подію «%s»? Учасники отримають сповіщення про скасування.', button1='Видалити', button2='Назад',
    timeout=0, whileDead=true, hideOnEscape=true, preferredIndex=3,
    OnAccept=function(_,callback) if type(callback)=='function' then callback() end end,
}
for _,options in ipairs({catalog.dungeon,catalog.raid,catalog.pvp,catalog.legacy and catalog.legacy.dungeon,catalog.legacy and catalog.legacy.raid}) do
    if options then
        for _,entry in ipairs(options) do if entry.value~='' then activityLabels[entry.value]=entry.label end end
    end
end
local function displayEventTitle(e)
    if type(e) ~= 'table' then return '' end
    local title = type(e.title) == 'string' and e.title or ''
    if catalog and type(catalog.IsCanonicalTitle) == 'function' and catalog.IsCanonicalTitle(e.activity, title) then
        return activityLabels[e.activity] or title
    end
    return title
end
function Events:DisplayTitle(e)
    return displayEventTitle(e)
end
local function validActivity(kind, id)
    if id=='' then return true end
    if type(id)~='string' then return false end
    if catalog and catalog.IsValidActivity then return catalog.IsValidActivity(kind, id) end
    for _,entry in ipairs(catalog[kind] or {}) do if entry.value==id then return true end end
    return false
end

local function validText(s, low, high)
    if type(issecretvalue) == 'function' and issecretvalue(s) then return false end
    return type(s) == 'string' and #s >= low and #s <= high and not s:find('[%z\1-\31\127]')
end
local function validRealm(realm)
    if OldKraken.Database and type(OldKraken.Database.IsValidRealm) == 'function' then
        return OldKraken.Database:IsValidRealm(realm)
    end
    return validText(realm, 1, 128)
end
local function resolveRealm()
    if OldKraken.Database and type(OldKraken.Database.GetRealmScope) == 'function' then
        return OldKraken.Database:GetRealmScope()
    end
    local realm = type(GetRealmName) == 'function' and GetRealmName() or nil
    if validRealm(realm) then return realm end
    if type(issecretvalue) == 'function' and issecretvalue(realm) then return nil end
    if realm == '' then return 'Forever' end
    return nil
end
local function eventKey(owner, id) return owner .. '\001' .. id end
local function validID(s) return validText(s, 1, 64) and s:match('^[%w%-]+$') ~= nil end
local function count(t) local n=0; for _ in pairs(t) do n=n+1 end; return n end
local function acceptedCount(e)
    local n=0; for name in pairs(e.people) do if (e.statuses[name] or 'accepted')=='accepted' then n=n+1 end end; return n
end
local function statusCount(e, st)
    local n=0; for name in pairs(e.people) do if (e.statuses[name] or 'accepted')==st then n=n+1 end end; return n
end
local function character()
    if type(UnitName) ~= 'function' then return nil end
    local a,b = UnitName('player')
    if not validText(a,1,128) then return nil end
    if type(b) == 'string' and b ~= '' then return a .. ' ' .. b end
    return a
end
local function usable(value,kind)
    return type(value)==kind and not (type(issecretvalue)=='function' and issecretvalue(value))
end
local rosterMembers, rosterOnline, rosterLoaded = {}, {}, false

local function invalidateRosterCache()
    rosterLoaded = false
end

local function ensureRosterCache()
    if rosterLoaded then return end
    if type(GetNumGuildMembers) ~= 'function' or type(GetGuildRosterInfo) ~= 'function' then return end
    local ok, total = pcall(GetNumGuildMembers)
    if not ok or not usable(total, 'number') or total <= 0 or total > 10000 then return end
    local expected = math.floor(total)
    local members, onlineMap, validCount = {}, {}, 0
    for i = 1, expected do
        local success, name, _, _, _, _, _, _, _, isOnline, _, class = pcall(GetGuildRosterInfo, i)
        if success and usable(name, 'string') and name ~= '' then
            validCount = validCount + 1
            members[name] = (usable(class, 'string') and class ~= '') and class or true
            if (usable(isOnline, 'boolean') and isOnline) or (usable(isOnline, 'number') and isOnline == 1) then
                onlineMap[name] = true
            end
        end
    end
    if validCount == expected and next(members) then
        rosterMembers, rosterOnline, rosterLoaded = members, onlineMap, true
    end
end

local function isGuildMember(name)
    if type(name) ~= 'string' or name == '' or #name > 128 then return false end
    ensureRosterCache()
    return rosterLoaded and rosterMembers[name] ~= nil
end

local function isGuildMemberOnline(name)
    if type(name) ~= 'string' or name == '' or #name > 128 then return false end
    if name == identity then return true end
    ensureRosterCache()
    return rosterLoaded and rosterOnline[name] == true
end

local function participantClasses()
    ensureRosterCache()
    local classes={}
    if rosterLoaded then
        for name, class in pairs(rosterMembers) do
            if type(class) == 'string' then classes[name] = class end
        end
    end
    if type(UnitName)=='function' and type(UnitClass)=='function' then
        local units={'player'}; local raid=false
        if type(IsInRaid)=='function' then local ok,value=pcall(IsInRaid); if ok and (usable(value,'boolean') or usable(value,'number')) then raid=value==true or value==1 end end
        for i=1,raid and 40 or 4 do units[#units+1]=(raid and 'raid' or 'party')..i end
        for _,unit in ipairs(units) do
            local ok,first,last=pcall(UnitName,unit); local got,_,class=pcall(UnitClass,unit)
            if ok and got and usable(first,'string') and first~='' and usable(class,'string') and class~='' then
                local name=first; if usable(last,'string') and last~='' then name=name..' '..last end
                classes[name]=class
            end
        end
    end
    return classes
end
local function participantName(name,classes)
    local class=classes[name]
    local color=class and type(RAID_CLASS_COLORS)=='table' and RAID_CLASS_COLORS[class]
    if type(color)=='table' and usable(color.r,'number') and usable(color.g,'number') and usable(color.b,'number') then
        local function channel(v) return math.floor(math.max(0,math.min(1,v))*255) end
        return string.format('|cff%02x%02x%02x%s|r',channel(color.r),channel(color.g),channel(color.b),name)
    end
    return name
end
local function participantRoleStatus(role,status)
    return (catalog.roleIcons[role] or '')..' |c'..(roleColors[role] or 'ffb5b5b5')..(roles[role] or role)..'|r · |c'..(statusColors[status] or 'ffb5b5b5')..(statuses[status] or T('Невідомо'))..'|r'
end
local function participantLabel(name,role,status,classes)
    return participantName(name,classes)..' · '..participantRoleStatus(role,status)
end
local function save()
    if not storage then return end
    storage.owned, storage.observed, storage.intents, storage.sequence, storage.assistantSeen = {}, {}, {}, sequence, assistantSeen
    for key, e in pairs(directEvents) do
        if e.owner == identity then storage.owned[key] = e else storage.observed[key] = e end
    end
    for key, intent in pairs(intents) do storage.intents[key] = intent end
end
local function encodeAssistants(e)
    local names = {}
    for name in pairs(type(e.assistants) == 'table' and e.assistants or {}) do names[#names + 1] = name end
    table.sort(names)
    local f = {e.id, e.assistantRev or 0, #names}
    for _, name in ipairs(names) do f[#f + 1] = name end
    return codec._pack(f)
end
local function wireKind(e)
    return (e and e.kind == 'pvp') and 'guild' or (e and e.kind)
end
local function wireActivity(e)
    return (e and e.kind == 'pvp') and '' or ((e and e.activity) or '')
end
local function hasEventMeta(e)
    if type(e) ~= 'table' then return false end
    if e.kind == 'pvp' then return true end
    if e.staticOnly == true then return true end
    if type(e.attendance) == 'table' and next(e.attendance) ~= nil then return true end
    if type(e.notes) == 'table' and next(e.notes) ~= nil then return true end
    return false
end
local function isAllowedInStaticEvent(e, name)
    if not e or e.staticOnly ~= true then return true end
    if not name or name == '' then return false end
    if name == e.owner then return true end
    if type(e.assistants) == 'table' and e.assistants[name] == true then return true end
    return type(e.people) == 'table' and e.people[name] ~= nil
end
local function encode(e)
    local names = {}; for name in pairs(e.people) do names[#names+1] = name end
    table.sort(names)
    local f = {e.id,e.owner,e.rev,e.when,wireKind(e),e.size,e.cancelled and '1' or '0',e.title,e.description,#names}
    for _, name in ipairs(names) do f[#f+1]=name; f[#f+1]=e.people[name] end
    f[#f+1]=wireActivity(e)
    local codes={}; for _,name in ipairs(names) do codes[#codes+1]=statusCode[(e.statuses or {})[name] or 'accepted'] end
    f[#f+1]=table.concat(codes)
    return codec._pack(f)
end
local function decode(sender, payload, isRelay)
    local f = codec._unpackFields(payload, 212)
    if not f or #f < 10 then return nil end
    local id, owner, rev, when, kind, size, cancelled, title, description, n = unpack(f,1,10)
    rev, when, size, n = tonumber(rev), tonumber(when), tonumber(size), tonumber(n)
    if not validID(id) or not validText(owner,1,128) or (not isRelay and sender ~= owner)
        or not rev or rev % 1 ~= 0 or rev < 1 or rev > 2147483647
        or not when or when % 1 ~= 0 or when < GetServerTime()-172800 or when > GetServerTime()+31622400
        or not kinds[kind] or not size or size % 1 ~= 0 or size < 2 or size > 40
        or (cancelled ~= '0' and cancelled ~= '1') or not validText(title,1,100)
        or not validText(description,0,400) or not n or n % 1 ~= 0 or n < 0 or n > 100 or (#f < 10 + n*2 or #f > 12 + n*2) then return nil end
    local activity=f[11+n*2] or ''
    if not validActivity(kind,activity) then return nil end
    local codes=f[12+n*2]
    if codes and (#codes~=n or codes:find('[^PARD]')) then return nil end
    local people, personStatuses = {}, {}
    for i=1,n do
        local name, role = f[9+i*2], f[10+i*2]
        if not validText(name,1,128) or not roles[role] or people[name] then return nil end
        people[name] = role
        personStatuses[name]=codes and codeStatus[codes:sub(i,i)] or 'accepted'
    end
    local e={id=id,owner=owner,rev=rev,when=when,kind=kind,size=size,cancelled=cancelled=='1',title=title,description=description,people=people,statuses=personStatuses,attendance={},notes={},activity=activity}
    if acceptedCount(e)>size then return nil end
    return e
end
local function encodeMeta(e)
    local names = {}; for name in pairs(e.people) do names[#names + 1] = name end
    table.sort(names)
    local pvpAct = (e.kind == 'pvp' and type(e.activity) == 'string') and e.activity or ''
    local hasAtt, attList = false, {}
    local noteParts = {}
    local attMap = type(e.attendance) == 'table' and e.attendance or {}
    local noteMap = type(e.notes) == 'table' and e.notes or {}
    for idx, name in ipairs(names) do
        local a = attMap[name]
        if a == 'maybe' or a == 'late' then hasAtt = true end
        attList[idx] = attCode[a] or 'G'
        local note = noteMap[name]
        if type(note) == 'string' and note ~= '' then
            noteParts[#noteParts + 1] = idx .. '\003' .. note
        end
    end
    local fields = {
        e.id,
        e.rev,
        pvpAct,
        #names,
        hasAtt and table.concat(attList) or '',
        #noteParts > 0 and table.concat(noteParts, '\002') or '',
    }
    if e.staticOnly == true then
        fields[7] = '1'
    end
    return codec._pack(fields)
end
local function decodeMeta(sender, payload)
    if type(payload) ~= 'string' or #payload > 2560 or not validText(sender, 1, 128) then return nil end
    local f = codec._unpackFields(payload, 7)
    if not f or (#f ~= 6 and #f ~= 7) then return nil end
    local id, rev, pvpAct, n, attCodes, packedNotes = f[1], tonumber(f[2]), f[3] or '', tonumber(f[4]), f[5] or '', f[6] or ''
    local staticFlag = f[7] or ''
    if staticFlag ~= '' and staticFlag ~= '0' and staticFlag ~= '1' then return nil end
    if not validID(id) or not rev or rev % 1 ~= 0 or rev < 1 or rev > 2147483647 then return nil end
    if pvpAct ~= '' and not validActivity('pvp', pvpAct) then return nil end
    if not n or n % 1 ~= 0 or n < 0 or n > 100 then return nil end
    if attCodes ~= '' and (#attCodes ~= n or attCodes:find('[^GML]')) then return nil end
    local parsedNotes = {}
    if packedNotes ~= '' then
        for chunk in packedNotes:gmatch('[^\002]+') do
            local idxStr, note = chunk:match('^(%d+)\003(.*)$')
            local idx = tonumber(idxStr)
            if not idx or idx < 1 or idx > n or parsedNotes[idx] ~= nil or not validText(note, 1, 40) then return nil end
            parsedNotes[idx] = note
        end
    end
    return {
        id = id,
        owner = sender,
        rev = rev,
        pvpActivity = pvpAct,
        n = n,
        attCodes = attCodes,
        parsedNotes = parsedNotes,
        staticOnly = staticFlag == '1',
        receivedAt = type(GetServerTime) == 'function' and GetServerTime() or 0,
    }
end
local function applyMetaToEvent(e, meta)
    if not e or e.cancelled or e.rev ~= meta.rev then return false end
    local orderedNames = {}; for name in pairs(e.people) do orderedNames[#orderedNames + 1] = name end
    table.sort(orderedNames)
    if #orderedNames ~= meta.n then return false end
    if meta.pvpActivity ~= '' then
        e.kind = 'pvp'
        e.activity = meta.pvpActivity
    elseif e.kind == 'pvp' then
        e.kind = 'guild'
        e.activity = ''
    end
    local attendance, notes = {}, {}
    if meta.attCodes ~= '' then
        for i = 1, #orderedNames do
            local a = codeAtt[meta.attCodes:sub(i, i)]
            if a then attendance[orderedNames[i]] = a end
        end
    end
    for idx, note in pairs(meta.parsedNotes) do
        local name = orderedNames[idx]
        if name then notes[name] = note end
    end
    e.attendance = attendance
    e.notes = notes
    e.staticOnly = meta.staticOnly == true and true or nil
    e.metaRev = meta.rev
    e.hasMeta = true
    return true
end
local function prunePendingMeta(now)
    now = now or (type(GetServerTime) == 'function' and GetServerTime() or 0)
    for k, entry in pairs(pendingMeta) do
        if not entry or (now - (entry.receivedAt or 0)) > PENDING_META_TTL then
            pendingMeta[k] = nil
        end
    end
end
local function storePendingMeta(key, meta)
    local now = type(GetServerTime) == 'function' and GetServerTime() or 0
    prunePendingMeta(now)
    local cur = pendingMeta[key]
    if cur and cur.rev > meta.rev then return end
    if not cur and count(pendingMeta) >= MAX_PENDING_META then
        local oldestKey, oldestTs = nil, math.huge
        for k, entry in pairs(pendingMeta) do
            if (entry.receivedAt or 0) < oldestTs then oldestTs = entry.receivedAt or 0; oldestKey = k end
        end
        if oldestKey then pendingMeta[oldestKey] = nil end
    end
    pendingMeta[key] = meta
end
local function restoreMeta(valid, saved)
    valid.attendance = {}
    valid.notes = {}
    if type(saved) ~= 'table' or valid.cancelled then return end
    if saved.kind == 'pvp' and validActivity('pvp', saved.activity or '') then
        valid.kind = 'pvp'
        valid.activity = saved.activity or ''
    end
    if type(saved.attendance) == 'table' then
        for name, att in pairs(saved.attendance) do
            if valid.people[name] and (att == 'maybe' or att == 'late') then valid.attendance[name] = att end
        end
    end
    if type(saved.notes) == 'table' then
        for name, note in pairs(saved.notes) do
            if valid.people[name] and type(note) == 'string' then
                local clean = trimNote(note)
                if clean ~= '' then valid.notes[name] = clean end
            end
        end
    end
    if saved.staticOnly == true then valid.staticOnly = true end
    if saved.staticOrigin == true and valid.owner == identity then valid.staticOrigin = true end
    if valid.owner == identity and type(saved.sourceStaticId) == 'string' and saved.sourceStaticId ~= '' then
        valid.sourceStaticId = saved.sourceStaticId
    end
    if type(saved.metaRev) == 'number' and saved.metaRev == valid.rev then valid.metaRev = saved.metaRev end
    if saved.hasMeta == true or hasEventMeta(valid) then valid.hasMeta = true end
end
local function fire() OldKraken:Fire('GUILD_EVENTS_CHANGED') end
local function isLegacyOwner(owner)
    if not owner or owner == identity or not comm or type(comm.GetRosterVersion) ~= 'function' or type(comm.CompareVersions) ~= 'function' then
        return false
    end
    local ver = comm:GetRosterVersion(owner)
    if type(ver) ~= 'string' or ver == '' then return false end
    local cmp = comm:CompareVersions(ver, '0.5.12-alpha.1')
    return cmp ~= nil and cmp < 0
end
local function intentApplied(e, intent)
    if intent.role == 'leave' then return not e.people[identity] end
    if e.cancelled then return true end
    if e.people[identity] ~= intent.role or e.statuses[identity] == 'rejected' then return false end
    local curAtt = type(e.attendance) == 'table' and e.attendance[identity] or nil
    local curNote = (type(e.notes) == 'table' and e.notes[identity]) or ''
    return curAtt == intent.attendance and curNote == (intent.note or '')
end
local function resolveIntent(e, key)
    local intent = intents[key]
    if not intent then return false end
    if intentApplied(e, intent) then
        intents[key] = nil
        return true
    end
    if intent.role == 'leave' or e.cancelled then return false end
    if e.people[identity] ~= intent.role or e.statuses[identity] == 'rejected' then return false end
    local curAtt = type(e.attendance) == 'table' and e.attendance[identity] or nil
    local curNote = (type(e.notes) == 'table' and e.notes[identity]) or ''
    local legacy = isLegacyOwner(e.owner)
    if legacy and (curAtt == intent.attendance or curAtt == nil) then
        intents[key] = nil
        if intent.attendance or intent.note then
            chatInfo(T('Old Kraken: заявку прийнято без статусу участі/нотатки (старіша версія організатора).'))
        end
        return true
    end
    if curAtt == intent.attendance and curNote == '' and (intent.note or '') ~= '' and e.metaRev == e.rev then
        intents[key] = nil
        chatInfo(T('Old Kraken: заявку прийнято без нотатки через обмеження розміру повідомлення.'))
        return true
    end
    return false
end

local function receiveEvent(sender, _, payload, isAnnouncement, isRelay, cancellationOnly)
    if not active then return end
    local e = decode(sender, payload, isRelay)
    if not e then relayStats.invalid_payload=relayStats.invalid_payload+1; return end
    local key = eventKey(e.owner,e.id)

    if isRelay then
        -- A relay is display-only: never accept cancellations or announcements
        -- through it, and never let it replace a directly received owner snapshot.
        if cancellationOnly or isAnnouncement or e.cancelled then relayStats.rejected_relay_cancelled=relayStats.rejected_relay_cancelled+1; return end
        if sender == e.owner or e.owner == identity then relayStats.rejected_relay_sender=relayStats.rejected_relay_sender+1; return end
        local direct = directEvents[key]
        if direct and (direct.when~=e.when or wireKind(direct)~=wireKind(e) or direct.title~=e.title
            or direct.description~=e.description or direct.size~=e.size or wireActivity(direct)~=wireActivity(e)) then relayStats.rejected_relay_mismatch=relayStats.rejected_relay_mismatch+1; return end
        local previous = relayEvents[key]
        if not direct and not previous and not events[key] and count(events)>=100 then relayStats.rejected_capacity=relayStats.rejected_capacity+1; return end
        if previous then
            if previous.rev > e.rev then relayStats.rejected_relay_stale=relayStats.rejected_relay_stale+1; return end
            if previous.rev == e.rev and encode(previous) ~= payload then relayStats.rejected_relay_equivocation=relayStats.rejected_relay_equivocation+1; return end
        end
        e.relayed = true
        e.ownerRev = direct and direct.rev or 0
        relayEvents[key] = e
        storage.relays[key] = payload
        if not direct then events[key] = e end
        fire()
        return
    end

    local old = directEvents[key]
    if old then
        if old.rev > e.rev then relayStats.rejected_direct_stale=relayStats.rejected_direct_stale+1; return end
        if old.rev == e.rev then
            if encode(old) ~= payload then relayStats.rejected_direct_equivocation=relayStats.rejected_direct_equivocation+1; return end
            if resolveIntent(old, key) then
                save(); fire()
            end
            return
        end
    elseif not events[key] and count(events) >= 100 then
        relayStats.rejected_capacity=relayStats.rejected_capacity+1; return
    end

    e.relayed = nil
    e.ownerRev = e.rev
    e.versions = old and old.versions or nil
    e.assistants = old and old.assistants or {}
    e.assistantRev = old and old.assistantRev or 0
    if not e.cancelled and old and old.kind == 'pvp' and e.kind == 'guild' and e.activity == '' then
        e.kind = old.kind
        e.activity = old.activity
    end
    local pm = pendingMeta[key]
    if pm then
        if not e.cancelled and pm.rev == e.rev then
            applyMetaToEvent(e, pm)
        end
        if pm.rev <= e.rev or e.cancelled then pendingMeta[key] = nil end
    end
    if e.cancelled then
        e.attendance, e.notes = {}, {}
        pendingMeta[key] = nil
    end
    directEvents[key] = e
    events[key] = e
    -- Any direct owner snapshot supersedes the cached relay, even if its
    -- untrusted revision number is larger than the owner's current revision.
    relayEvents[key], storage.relays[key] = nil, nil

    resolveIntent(e, key)

    local participant=e.people[identity] and e.statuses[identity]~='rejected'
    if not e.people[identity] and old and old.people[identity] and old.statuses[identity]~='rejected' then participant=true end
    if e.cancelled and e.owner~=identity and participant and not storage.cancelledSeen[key] then
        storage.cancelledSeen[key]=e.when+172800
        OldKraken:Fire('GUILD_EVENTS_CANCELLED',key,e)
    end
    if not e.cancelled then storage.cancelledSeen[key]=nil end
    save(); fire()
    if isAnnouncement and not old and e.owner~=identity and not e.cancelled then
        local created=tonumber(e.id:match('^(%d+)%-'))
        local age=created and GetServerTime()-created
        if age and age>=0 and age<=120 then
            if e.hasMeta or not (type(C_Timer) == 'table' and type(C_Timer.After) == 'function') then
                OldKraken:Fire('GUILD_EVENTS_NEW',key,e)
            else
                local expectedKey, expectedProfile = key, profile
                C_Timer.After(1, function()
                    if not active or profile ~= expectedProfile then return end
                    local latest = events[expectedKey]
                    if latest and not latest.cancelled and latest.owner ~= identity then
                        OldKraken:Fire('GUILD_EVENTS_NEW', expectedKey, latest)
                    end
                end)
            end
        end
    end
end
comm:RegisterHandler('CEVENT', function(sender,id,payload) receiveEvent(sender,id,payload,false) end)
comm:RegisterHandler('CVNEW', function(sender,id,payload) receiveEvent(sender,id,payload,true) end)
comm:RegisterHandler('CVCANCEL', function(sender,id,payload) receiveEvent(sender,id,payload,false,true,true) end)
comm:RegisterHandler('CVSTATE', function(sender,id,payload) receiveEvent(sender,id,payload,false,true) end)

local function canPerformRole(name,role)
    return role=='flex' or codec:CanPerformRole(name,role)
end
local function canDecideRole(name,role)
    -- Existing signups were checked when received; the shared role cache may
    -- have been cleared since then or lost when the organizer reloaded.
    local available=codec:GetGameRoles(name) or (codec.roleCapabilities and codec.roleCapabilities[name])
    return not available or role=='flex' or available[role]==true
end
local function updateSignup(sender, owner, id, role, version, att, note)
    local key = eventKey(owner,id)
    local e = events[key]
    if not e or e.owner ~= identity or e.cancelled or not validText(sender,1,128)
        or (role ~= 'leave' and not roles[role]) or not version or version % 1 ~= 0 or version < 1 or version > 9000000000000000 then return end
    if role~='leave' and not canPerformRole(sender,role) then return end
    if role~='leave' and e.staticOnly and not isAllowedInStaticEvent(e,sender) then return end
    e.versions = e.versions or {}
    if e.versions[sender] and e.versions[sender] >= version then dirty[key]=true; return end
    if not e.versions[sender] and count(e.versions) >= 200 then return end
    if role ~= 'leave' and not e.people[sender] and count(e.people) >= 100 then return end
    local previous = e.people[sender]
    local previousStatus=e.statuses[sender]
    e.attendance = e.attendance or {}
    e.notes = e.notes or {}
    local prevAtt = e.attendance[sender]
    local prevNote = e.notes[sender]
    if e.rev >= 2147483647 then return end
    local defaultStatus = acceptedCount(e) >= e.size and 'reserve' or 'pending'
    e.people[sender] = role ~= 'leave' and role or nil
    e.statuses[sender] = role~='leave' and (sender==identity and 'accepted' or ((previousStatus and previousStatus~='rejected') and previousStatus or defaultStatus)) or nil
    if role == 'leave' then
        e.attendance[sender] = nil
        e.notes[sender] = nil
    else
        e.attendance[sender] = (att == 'maybe' or att == 'late') and att or nil
        local cleanNote = trimNote(note)
        e.notes[sender] = cleanNote ~= '' and cleanNote or nil
    end
    if sender==identity and e.statuses[sender]=='accepted' and acceptedCount(e)>e.size then e.people[sender],e.statuses[sender],e.attendance[sender],e.notes[sender]=previous,previousStatus,prevAtt,prevNote; return end
    e.rev = e.rev + 1
    if #encode(e) > 2560 then
        e.people[sender],e.statuses[sender],e.attendance[sender],e.notes[sender] = previous,previousStatus,prevAtt,prevNote; e.rev = e.rev - 1; return
    end
    local noteDropped = false
    if hasEventMeta(e) and #encodeMeta(e) > 2560 then
        if e.notes[sender] ~= nil then noteDropped = true end
        e.notes[sender] = nil
        if #encodeMeta(e) > 2560 then
            e.people[sender],e.statuses[sender],e.attendance[sender],e.notes[sender] = previous,previousStatus,prevAtt,prevNote; e.rev = e.rev - 1; return
        end
    end
    e.versions[sender] = version
    dirty[key] = true
    if hasEventMeta(e) or noteDropped then
        metaDirty[key] = true
        e.metaNotify = noteDropped or nil
    end
    if sender == identity then intents[key] = nil end
    save(); fire()
    if sender ~= identity and role ~= 'leave' and (not previous or previousStatus=='rejected') then
        OldKraken:Fire('GUILD_EVENTS_NEW_SIGNUP',key,e,sender,role)
    end
    return true
end
comm:RegisterHandler('CEVMETA', function(sender, _, payload)
    if not active then return end
    local meta = decodeMeta(sender, payload)
    if not meta then return end
    local key = eventKey(sender, meta.id)
    local e = directEvents[key]
    if not e then
        if count(events) < 100 then storePendingMeta(key, meta) end
        return
    end
    if e.owner ~= sender or sender == identity or e.relayed or e.cancelled then
        pendingMeta[key] = nil
        return
    end
    if e.rev > meta.rev then return end
    if e.rev < meta.rev then
        storePendingMeta(key, meta)
        return
    end
    if e.metaRev and e.metaRev >= meta.rev then return end
    if applyMetaToEvent(e, meta) then
        pendingMeta[key] = nil
        resolveIntent(e, key)
        save()
        fire()
    end
end)
comm:RegisterHandler('CEVRSVP', function(sender, _, payload)
    if not active then return end
    local f = codec._unpackFields(payload,7)
    if not f or #f<4 or #f>7 or f[1]~=identity or not validID(f[2]) then return end
    if f[5] and f[5] ~= '' then
        if not f[5]:match('^[01][01][01]$') then return end
        local available=codec:GetGameRoles(sender) or {tank=f[5]:sub(1,1)=='1',healer=f[5]:sub(2,2)=='1',dps=f[5]:sub(3,3)=='1'}
        if f[3]~='leave' and f[3]~='flex' and not available[f[3]] then return end
        codec.roleCapabilities=codec.roleCapabilities or {}; codec.roleCapabilities[sender]=available
    end
    local att = (f[6] == 'maybe' or f[6] == 'late') and f[6] or nil
    local note = f[7] and trimNote(f[7]) or ''
    updateSignup(sender,f[1],f[2],f[3],tonumber(f[4]),att,note)
end)
comm:RegisterHandler('CEVQUERY', function(_, _, payload)
    if not active or payload ~= '' then return end
    local now = GetTime(); if now - lastQuery < 60 then return end; lastQuery = now
    for key,e in pairs(events) do
        if e.owner == identity then
            dirty[key]=true
            if (e.assistantRev or 0) > 0 or (type(e.assistants) == 'table' and next(e.assistants) ~= nil) then
                astDirty[key] = true
            end
            if not e.cancelled and hasEventMeta(e) then metaDirty[key] = true end
        end
    end
    for key in pairs(storage.relays) do relayDirty[key]=true end
end)

local MAX_REV = 2147483647
local MAX_ASSISTANTS = 10
local MAX_ASSISTANT_SEEN = 500
local ASSISTANT_SEEN_TTL = 86400
local CEVACT_WINDOW = 10
local CEVACT_MAX_PER_WINDOW = 10
local REANNOUNCE_DELAY = 300

local function nextRequestID()
    actSeq = actSeq + 1
    return actSession .. '-' .. tostring(actSeq)
end

local function pruneAssistantSeen(now)
    local total = 0
    for k, ts in pairs(assistantSeen) do
        if type(ts) ~= 'number' or now - ts > ASSISTANT_SEEN_TTL then
            assistantSeen[k] = nil
        else
            total = total + 1
        end
    end
    while total > MAX_ASSISTANT_SEEN do
        local oldestKey, oldestTs
        for k, ts in pairs(assistantSeen) do
            if not oldestTs or ts < oldestTs then oldestKey, oldestTs = k, ts end
        end
        if not oldestKey then break end
        assistantSeen[oldestKey] = nil
        total = total - 1
    end
end

local function canEditEvent(e, actor)
    return type(e) == 'table' and not e.cancelled and not e.relayed and type(actor) == 'string' and actor ~= '' and e.owner == actor
end

local function canEditDescription(e, actor)
    if canEditEvent(e, actor) then return true end
    return type(e) == 'table' and not e.cancelled and not e.relayed
        and type(actor) == 'string' and actor ~= ''
        and type(e.assistants) == 'table' and e.assistants[actor] == true
        and isGuildMemberOnline(e.owner)
end

local function canManageSignups(e, actor)
    return canEditDescription(e, actor)
end

local function canReannounce(e, actor)
    return canEditDescription(e, actor)
        and type(e.when) == 'number' and e.when > GetServerTime()
end

local function sendGuildAnnouncement(title, when, size, accepted, staticOnly)
    if type(IsInGuild) ~= 'function' or not IsInGuild() then
        return false, 'no_guild'
    end
    local sendChat = (type(SendChatMessage) == 'function' and SendChatMessage)
        or (C_ChatInfo and type(C_ChatInfo.SendChatMessage) == 'function' and C_ChatInfo.SendChatMessage)
    if not sendChat then
        return false, 'no_api'
    end
    local cleanTitle = (tostring(title or ''):match('^%s*(.-)%s*$') or '')
    local maxSize = tonumber(size)
    local sizePart = ''
    if maxSize and maxSize > 0 then
        if type(accepted) == 'number' and accepted > 0 then
            sizePart = ' (' .. accepted .. '/' .. maxSize .. ')'
        else
            sizePart = ' (' .. maxSize .. T(' місць)')
        end
    end
    local staticPart = staticOnly == true and (' · ' .. T('Тільки для статика')) or ''
    local msg = (T('[Old Kraken] Івент: ') .. cleanTitle .. ' · ' .. date('%d.%m %H:%M', when) .. sizePart .. staticPart .. ' — /okr'):gsub('|c%x%x%x%x%x%x%x%x', ''):gsub('|r', '')
    local sent, err = pcall(sendChat, msg, 'GUILD')
    if not sent then
        return false, tostring(err)
    end
    return true
end

local function applyDescription(e, key, newDesc)
    if not validText(newDesc, 0, 400) or type(e.rev) ~= 'number' or e.rev % 1 ~= 0 or e.rev < 1 or e.rev >= MAX_REV then
        return false
    end
    local prevDesc, prevRev = e.description, e.rev
    e.description = newDesc
    e.rev = e.rev + 1
    if #encode(e) > 2560 then
        e.description, e.rev = prevDesc, prevRev
        return false
    end
    dirty[key] = true
    if hasEventMeta(e) then metaDirty[key] = true end
    save()
    fire()
    return true
end

local function applyDecision(e, key, name, status)
    if not e.people[name] or name == e.owner or not statuses[status] or status == 'pending' then return false end
    if type(e.rev) ~= 'number' or e.rev % 1 ~= 0 or e.rev < 1 or e.rev >= MAX_REV then return false end
    if (status == 'accepted' or status == 'reserve') and not canDecideRole(name, e.people[name]) then return false end
    if status == 'accepted' and e.statuses[name] ~= 'accepted' and acceptedCount(e) >= e.size then return false end
    if e.statuses[name] == status then return true end
    local previous = e.statuses[name]
    e.statuses[name] = status
    e.rev = e.rev + 1
    if #encode(e) > 2560 then
        e.statuses[name] = previous
        e.rev = e.rev - 1
        return false
    end
    dirty[key] = true
    if hasEventMeta(e) then metaDirty[key] = true end
    save()
    fire()
    return true
end

comm:RegisterHandler('CEVAST', function(sender, _, payload)
    if not active or not validText(sender, 1, 128) then return end
    local f = codec._unpackFields(payload, 3 + MAX_ASSISTANTS)
    if not f or #f < 3 then return end
    local id, aRev, cnt = f[1], tonumber(f[2]), tonumber(f[3])
    if not validID(id) or not aRev or aRev % 1 ~= 0 or aRev < 1 or aRev > MAX_REV then return end
    if not cnt or cnt % 1 ~= 0 or cnt < 0 or cnt > MAX_ASSISTANTS or #f ~= 3 + cnt then return end
    local key = eventKey(sender, id)
    local e = directEvents[key]
    if not e or e.owner ~= sender or sender == identity or e.relayed or e.cancelled then return end
    if (e.assistantRev or 0) >= aRev then return end
    local list = {}
    for i = 1, cnt do
        local name = f[3 + i]
        if not validText(name, 1, 128) or name == e.owner or list[name] then return end
        list[name] = true
    end
    e.assistants = list
    e.assistantRev = aRev
    save()
    fire()
end)

comm:RegisterHandler('CEVACT', function(sender, _, payload)
    if not active or type(payload) ~= 'string' or #payload > 600 then return end
    local f = codec._unpackFields(payload, 6)
    if not f or #f < 5 or #f > 6 then return end
    local owner, id, reqID, act, arg1, arg2 = f[1], f[2], f[3], f[4], f[5], f[6]
    if owner ~= identity then return end
    if not validText(sender, 1, 128) or sender == identity or not validID(id) or not validText(reqID, 1, 48) then return end
    if act ~= 'desc' and act ~= 'decide' then return end
    if act == 'desc' and #f ~= 5 then return end
    if act == 'decide' and #f ~= 6 then return end
    local key = eventKey(identity, id)
    local e = directEvents[key]
    if not e or e.owner ~= identity or e.relayed or e.cancelled then return end
    if type(e.assistants) ~= 'table' or e.assistants[sender] ~= true then return end
    if not isGuildMemberOnline(sender) then return end

    local now = GetTime()
    local bucket = actRate[sender]
    if not bucket then bucket = {}; actRate[sender] = bucket end
    local kept = {}
    for i = 1, #bucket do
        if now - bucket[i] <= CEVACT_WINDOW then kept[#kept + 1] = bucket[i] end
    end
    actRate[sender] = kept
    if #kept >= CEVACT_MAX_PER_WINDOW then return end
    kept[#kept + 1] = now

    local dedupKey = sender .. '\001' .. id .. '\001' .. reqID
    if assistantSeen[dedupKey] then return end

    local ok = false
    if act == 'desc' then
        ok = applyDescription(e, key, arg1)
    elseif act == 'decide' then
        ok = applyDecision(e, key, arg1, arg2)
    end
    if ok then
        assistantSeen[dedupKey] = GetServerTime()
        pruneAssistantSeen(GetServerTime())
        save()
    end
end)

local function validateEventFields(title, description, when, kind, size, activity)
    size = tonumber(size)
    activity = activity or ''
    if not validText(title, 1, 100) or not validText(description, 0, 400) or not kinds[kind]
        or not validActivity(kind, activity)
        or not size or size % 1 ~= 0 or size < 2 or size > 40
        or type(when) ~= 'number' or when <= GetServerTime() or when > GetServerTime() + 31622400 then
        return nil
    end
    return size, activity
end

function Events:CanEditEvent(key)
    return active and canEditEvent(events[key], identity) or false
end

function Events:CanEditDescription(key)
    return active and canEditDescription(events[key], identity) or false
end

function Events:CanManageSignups(key)
    return active and canManageSignups(events[key], identity) or false
end

local EVENT_ROLE_TO_ROTATION = { tank = 'T', healer = 'H', dps = 'D' }

local function buildEventRotationTarget(key, e)
    if not active or not storage or type(key) ~= 'string' or type(e) ~= 'table' then return nil end
    if e.owner ~= identity or e.cancelled or e.relayed then return nil end
    if type(storage.rotations) ~= 'table' then storage.rotations = {} end
    if type(storage.rotations[key]) ~= 'table' then storage.rotations[key] = {} end
    local classes = participantClasses()
    local names = {}
    if type(e.people) == 'table' then
        for name in pairs(e.people) do
            if type(name) == 'string' and name ~= '' then
                names[#names + 1] = name
            end
        end
    end
    table.sort(names)
    local roster = {}
    for i = 1, #names do
        local name = names[i]
        local st = type(e.statuses) == 'table' and e.statuses[name] or nil
        local att = type(e.attendance) == 'table' and e.attendance[name] or nil
        if att ~= 'maybe' and (st == 'accepted' or st == 'reserve') then
            local eventRole = e.people[name]
            roster[#roster + 1] = {
                name = name,
                classFile = classes and classes[name] or nil,
                role = EVENT_ROLE_TO_ROTATION[eventRole],
                reserve = (st == 'reserve'),
            }
        end
    end
    return {
        id = 'event:' .. key,
        name = e.title or '',
        size = tonumber(e.size) or 20,
        roster = roster,
        rotations = storage.rotations[key],
        isEvent = true,
        pruneUnlisted = true,
    }
end

function Events:GetRotationTarget(key)
    local e = type(key) == 'string' and events[key] or nil
    if not e then return nil end
    return buildEventRotationTarget(key, e)
end

function Events:GetNearestOwnedEventKey()
    if not active then return nil end
    local now = type(GetServerTime) == 'function' and GetServerTime() or 0
    local bestRaidKey, bestRaidDist = nil, nil
    local bestAnyKey, bestAnyDist = nil, nil
    for key, e in pairs(events) do
        if type(e) == 'table' and e.owner == identity and not e.cancelled and not e.relayed then
            local w = tonumber(e.when) or 0
            -- Prefer ongoing or upcoming events (allow up to 3h after start)
            if w >= now - 10800 then
                local dist = math.abs(w - now)
                if e.kind == 'raid' then
                    if not bestRaidDist or dist < bestRaidDist then
                        bestRaidKey, bestRaidDist = key, dist
                    end
                end
                if not bestAnyDist or dist < bestAnyDist then
                    bestAnyKey, bestAnyDist = key, dist
                end
            end
        end
    end
    return bestRaidKey or bestAnyKey
end

function Events:OpenRotation(key)
    local target = self:GetRotationTarget(key)
    if not target then return false end
    local statics = OldKraken.GuildStatics
    if not statics or type(statics.OpenRotationForTarget) ~= 'function' then return false end
    local opened = statics:OpenRotationForTarget(target, 'events')
    if opened and type(statics.SetLastRotationSource) == 'function' then
        statics:SetLastRotationSource('event', key)
    end
    return opened
end

local function addRosterMembersToEvent(e, roster)
    if type(e) ~= 'table' or type(roster) ~= 'table' then return 0 end
    e.people = type(e.people) == 'table' and e.people or {}
    e.statuses = type(e.statuses) == 'table' and e.statuses or {}
    local existing, accepted = 0, 0
    for name in pairs(e.people) do
        existing = existing + 1
        if (e.statuses[name] or 'accepted') == 'accepted' then
            accepted = accepted + 1
        end
    end
    local maxPeople = 100
    local maxSize = tonumber(e.size) or 20
    local added = 0
    for _, member in ipairs(roster) do
        if existing + added >= maxPeople then break end
        if type(member) == 'table' and validText(member.name, 1, 128) and roles[member.role] and not e.people[member.name] then
            local st = member.status == 'reserve' and 'reserve' or 'accepted'
            if st == 'accepted' and accepted >= maxSize then
                st = 'reserve'
            end
            local prevRole, prevStatus = e.people[member.name], e.statuses[member.name]
            e.people[member.name] = member.role
            e.statuses[member.name] = st
            if #encode(e) > 2560 then
                e.people[member.name] = prevRole
                e.statuses[member.name] = prevStatus
                break
            end
            added = added + 1
            if st == 'accepted' then accepted = accepted + 1 end
        end
    end
    return added
end

function Events:Create(title, description, when, kind, size, activity, initialRoster, staticOnly, sourceStaticId)
    if not active or count(events) >= 100 then return false end
    local validSize, validAct = validateEventFields(title, description, when, kind, size, activity)
    if not validSize then return false end
    sequence=sequence+1
    local id=tostring(GetServerTime())..'-'..tostring(math.random(100000,999999))..'-'..sequence
    local e={id=id,owner=identity,rev=1,when=when,kind=kind,size=validSize,cancelled=false,title=title,description=description,people={},statuses={},versions={},activity=validAct,assistants={},assistantRev=0}
    local hasInitialRoster = type(initialRoster) == 'table' and #initialRoster > 0
    if staticOnly == true then
        e.staticOnly = true
        e.staticOrigin = true
    elseif hasInitialRoster then
        e.staticOrigin = true
    end
    if type(sourceStaticId) == 'string' and sourceStaticId ~= '' then
        e.sourceStaticId = sourceStaticId
        e.staticOrigin = true
    end
    if type(initialRoster) == 'table' then
        addRosterMembersToEvent(e, initialRoster)
    end
    local key=eventKey(identity,id); events[key]=e; directEvents[key]=e; dirty[key]=true; newDirty[key]=true
    if hasEventMeta(e) then metaDirty[key]=true end
    save(); fire()
    if comm:SendProtocol('CVNEW', encode(e)) then dirty[key], newDirty[key] = nil, nil end
    if metaDirty[key] and comm:SendProtocol('CEVMETA', encodeMeta(e)) then metaDirty[key] = nil end
    return true, key
end

function Events:Edit(key, title, description, when, kind, size, activity)
    local e = events[key]
    if not active or not canEditEvent(e, identity) or type(e.rev) ~= 'number' or e.rev % 1 ~= 0 or e.rev < 1 or e.rev >= MAX_REV then
        return false
    end
    local validSize, validAct = validateEventFields(title, description, when, kind, size, activity)
    if not validSize or validSize < acceptedCount(e) then
        return false
    end
    local prevTitle, prevDesc, prevWhen, prevKind, prevSize, prevAct, prevRev =
        e.title, e.description, e.when, e.kind, e.size, e.activity, e.rev
    e.title = title
    e.description = description
    e.when = when
    e.kind = kind
    e.size = validSize
    e.activity = validAct
    e.rev = e.rev + 1
    if #encode(e) > 2560 then
        e.title, e.description, e.when, e.kind, e.size, e.activity, e.rev =
            prevTitle, prevDesc, prevWhen, prevKind, prevSize, prevAct, prevRev
        return false
    end
    dirty[key] = true
    if hasEventMeta(e) or prevKind == 'pvp' then
        metaDirty[key] = true
        if prevKind == 'pvp' and e.kind ~= 'pvp' then e.metaNotify = true end
    end
    save()
    fire()
    return true
end
local raidInvites
local function alreadyGrouped(name)
    return (type(UnitInRaid)=='function' and UnitInRaid(name)) or (type(UnitInParty)=='function' and UnitInParty(name))
end
local function canLeadInvites()
    local size=type(GetNumGroupMembers)=='function' and GetNumGroupMembers() or 0
    if not size or size==0 then return true end
    if type(UnitIsGroupLeader)~='function' then return true end
    return UnitIsGroupLeader('player') or (type(UnitIsGroupAssistant)=='function' and UnitIsGroupAssistant('player'))
end
function Events:PumpRaidInvites()
    local job=raidInvites
    if not job then return end
    local e=events[job.key]
    if not active or not e or e.owner~=identity or e.cancelled or e.kind~='raid' or GetTime()>job.expires then raidInvites=nil; return end
    if type(InCombatLockdown)=='function' and InCombatLockdown() then return end
    if not canLeadInvites() then raidInvites=nil; chatError(T('Old Kraken: для запрошень потрібні права лідера або помічника рейду.')); return end
    local inRaid=type(IsInRaid)=='function' and IsInRaid()
    local count=type(GetNumGroupMembers)=='function' and GetNumGroupMembers() or 0
    if not inRaid and count and count>0 then
        if not job.convertAt or GetTime()-job.convertAt>=5 then
            local convert=C_PartyInfo and C_PartyInfo.ConvertToRaid or ConvertToRaid
            if type(convert)~='function' then raidInvites=nil; chatError(T('Old Kraken: перетворіть групу на рейд вручну.')); return end
            local ok,result=pcall(convert); job.convertAt=GetTime()
            if not ok or result==false then raidInvites=nil; chatError(T('Old Kraken: не вдалося перетворити групу на рейд.')); end
        end
        return
    end
    if inRaid and count>=40 then raidInvites=nil; return end
    if not inRaid and job.sentSolo>=4 then return end
    while job.index<=#job.names do
        local name=job.names[job.index]; job.index=job.index+1
        if e.people[name] and e.statuses[name]=='accepted' and name~=identity and not alreadyGrouped(name) then
            local invite=C_PartyInfo and C_PartyInfo.InviteUnit or InviteUnit
            if type(invite)~='function' then raidInvites=nil; chatError(T('Old Kraken: API запрошень недоступний.')); return end
            local ok,result=pcall(invite,name)
            if not ok or result==false then
                job.failed=(job.failed or 0)+1
                if not job.warnedFail then
                    job.warnedFail=true
                    chatError(T('Old Kraken: не вдалося надіслати запрошення в рейд.'))
                end
                if job.index>#job.names then raidInvites=nil end
                return
            end
            if not inRaid then job.sentSolo=job.sentSolo+1 end
            return
        end
    end
    raidInvites=nil
end
local raidInviteFrame
local function queueRaidInvites(key,names)
    local e=events[key]
    if not active or not e or e.owner~=identity or e.cancelled or e.kind~='raid' or not canLeadInvites() then return false end
    if raidInvites and raidInvites.key~=key then return false end
    if not raidInvites then raidInvites={key=key,names={},seen={},index=1,sentSolo=0,expires=GetTime()+300} end
    local added=0
    for _,name in ipairs(names) do
        if name~=identity and e.people[name] and e.statuses[name]=='accepted' and not alreadyGrouped(name) and not raidInvites.seen[name] then
            raidInvites.names[#raidInvites.names+1]=name; raidInvites.seen[name]=true; added=added+1
        end
    end
    Events:PumpRaidInvites()
    if raidInvites and type(raidInviteFrame.Show)=='function' then raidInviteFrame:Show() end
    return added>0
end
function Events:InviteMember(key,name) return queueRaidInvites(key,{name}) end
function Events:InviteAll(key)
    local e=events[key]; if not e then return false end
    if window and window.filterEvent~=key then window.filterEvent=key; window.roleFilter=false end
    local roleFilter=window and window.roleFilter or false
    local names={}; for name,role in pairs(e.people) do
        if not roleFilter or role==roleFilter then names[#names+1]=name end
    end; table.sort(names)
    return queueRaidInvites(key,names)
end
raidInviteFrame=CreateFrame('Frame')
raidInviteFrame:RegisterEvent('GROUP_ROSTER_UPDATE')
if type(raidInviteFrame.Hide)=='function' then raidInviteFrame:Hide() end
raidInviteFrame:SetScript('OnEvent',function() Events:PumpRaidInvites(); if not raidInvites and type(raidInviteFrame.Hide)=='function' then raidInviteFrame:Hide() end end)
local inviteElapsed=0
raidInviteFrame:SetScript('OnUpdate',function(_,elapsed)
    if not raidInvites then
        inviteElapsed=0
        if type(raidInviteFrame.Hide)=='function' then raidInviteFrame:Hide() end
        return
    end
    inviteElapsed=inviteElapsed+elapsed
    if inviteElapsed>=0.8 then
        inviteElapsed=0; Events:PumpRaidInvites()
        if not raidInvites and type(raidInviteFrame.Hide)=='function' then raidInviteFrame:Hide() end
    end
end)

local function fitCancellation(e)
    -- Older saved events can fill the entire wire limit. Preserve the full
    -- participant list whenever possible, reducing optional details first.
    local originalDescription,originalActivity,originalTitle=e.description,e.activity,e.title
    local originalNotes,originalAttendance=e.notes,e.attendance
    local removed={}
    local function shorten(s)
        local last=#s; while last>0 and s:byte(last)>=128 and s:byte(last)<=191 do last=last-1 end
        return s:sub(1,last-1)
    end
    while #encode(e)>2560 and #e.description>0 do e.description=shorten(e.description) end
    if #encode(e)>2560 then e.notes, e.attendance = nil, nil end
    if #encode(e)>2560 then e.activity='' end
    while #encode(e)>2560 and #shorten(e.title)>0 do e.title=shorten(e.title) end
    if #encode(e)>2560 then
        local names={}; for name in pairs(e.people) do names[#names+1]=name end; table.sort(names)
        for _,name in ipairs(names) do
            removed[name]={role=e.people[name],status=e.statuses[name]}; e.people[name],e.statuses[name]=nil,nil
            if #encode(e)<=2560 then break end
        end
    end
    if #encode(e)>2560 then
        e.description,e.activity,e.title=originalDescription,originalActivity,originalTitle
        e.notes,e.attendance=originalNotes,originalAttendance
        for name,entry in pairs(removed) do e.people[name],e.statuses[name]=entry.role,entry.status end
        return false
    end
    return true
end
function Events:Cancel(key)
    local e=events[key]; if not active or not e or e.owner~=identity or e.cancelled or e.rev>=2147483647 then return false end
    local prevNotes, prevAttendance, prevStaticOnly = e.notes, e.attendance, e.staticOnly
    e.cancelled=true; e.rev=e.rev+1; e.notes, e.attendance, e.staticOnly = {}, {}, nil
    if not fitCancellation(e) then
        e.cancelled=false; e.rev=e.rev-1; e.notes, e.attendance, e.staticOnly = prevNotes, prevAttendance, prevStaticOnly; return false
    end
    metaDirty[key]=nil; pendingMeta[key]=nil; dirty[key]=true
    if storage and type(storage.rotations) == 'table' then storage.rotations[key] = nil end
    save(); fire(); return true
end
function Events:SetStaticOnly(key, enabled)
    local e = events[key]
    if not active or not e or e.owner ~= identity or e.cancelled then return false end
    if type(e.rev) ~= 'number' or e.rev % 1 ~= 0 or e.rev < 1 or e.rev >= MAX_REV then return false end
    local prevStaticOnly = e.staticOnly == true
    local nextVal = enabled == true
    if prevStaticOnly == nextVal then return true end
    e.staticOnly = nextVal and true or nil
    e.staticOrigin = true
    e.rev = e.rev + 1
    dirty[key] = true
    metaDirty[key] = true
    if prevStaticOnly and not nextVal then
        e.metaNotify = true
    end
    save()
    fire()
    return true
end
function Events:GetStaticSyncCandidates(key)
    local e = events[key]
    if not active or not e or e.owner ~= identity or e.cancelled or e.relayed then return {} end
    local statics = OldKraken.GuildStatics
    if not statics then return {} end
    if type(e.sourceStaticId) == 'string' and e.sourceStaticId ~= '' and type(statics.GetStatic) == 'function' then
        local linked = statics:GetStatic(e.sourceStaticId)
        if type(linked) == 'table' and linked.rl == identity then
            return { linked }
        end
    end
    local out = {}
    if type(statics.ListStatics) == 'function' then
        local list = statics:ListStatics()
        if type(list) == 'table' then
            for i = 1, #list do
                local s = list[i]
                if type(s) == 'table' and s.rl == identity then
                    out[#out + 1] = s
                end
            end
        end
    end
    return out
end
function Events:AddMissingFromStatic(key, staticId)
    local e = events[key]
    if not active or not e then return false, 'not_found' end
    if e.owner ~= identity or e.cancelled or e.relayed then return false, 'not_owner' end
    if e.staticOnly ~= true then return false, 'not_static_only' end
    if type(e.rev) ~= 'number' or e.rev % 1 ~= 0 or e.rev < 1 or e.rev >= MAX_REV then return false, 'max_rev' end
    local statics = OldKraken.GuildStatics
    if not statics then return false, 'no_statics' end
    local s = nil
    local targetId = (type(staticId) == 'string' and staticId ~= '') and staticId or e.sourceStaticId
    if type(targetId) == 'string' and targetId ~= '' and type(statics.GetStatic) == 'function' then
        local candidate = statics:GetStatic(targetId)
        if type(candidate) == 'table' and candidate.rl == identity then
            s = candidate
        end
    end
    if not s and not (type(staticId) == 'string' and staticId ~= '') then
        local candidates = self:GetStaticSyncCandidates(key)
        if #candidates == 1 then
            s = candidates[1]
        elseif #candidates > 1 then
            return false, 'choose_static'
        end
    end
    if not s then return false, 'no_static' end
    local linkChanged = false
    if type(s.id) == 'string' and s.id ~= '' and e.sourceStaticId ~= s.id then
        e.sourceStaticId = s.id
        e.staticOrigin = true
        linkChanged = true
    end
    local roster = nil
    if type(statics.BuildEventSeed) == 'function' then
        local seed = statics:BuildEventSeed(s)
        roster = seed and seed.roster or nil
    end
    if type(roster) ~= 'table' or #roster == 0 then
        if linkChanged then save() end
        return true, 0, s.name
    end
    local added = addRosterMembersToEvent(e, roster)
    if added > 0 then
        e.rev = e.rev + 1
        dirty[key] = true
        if hasEventMeta(e) then metaDirty[key] = true end
        save()
        fire()
    elseif linkChanged then
        save()
    end
    return true, added, s.name
end
function Events:Signup(key, role, attendance, note)
    local e=events[key]
    if not active or not e or e.relayed or e.cancelled or (role~='leave' and not roles[role]) then return false end
    if role~='leave' and not canPerformRole(identity,role) then return false end
    if role~='leave' and e.staticOnly and not isAllowedInStaticEvent(e,identity) then return false end
    if role~='leave' and e.owner==identity and e.statuses[identity]~='accepted' and acceptedCount(e)>=e.size then return false end
    local cleanAtt = (attendance == 'maybe' or attendance == 'late') and attendance or nil
    local cleanNote = role ~= 'leave' and trimNote(note) or ''
    sequence=math.max(sequence+1,GetServerTime()*1000)
    local intent={role=role,version=sequence,attendance=cleanAtt,note=cleanNote~='' and cleanNote or nil}
    if e.owner==identity then
        if not updateSignup(identity,e.owner,e.id,role,intent.version,cleanAtt,cleanNote) then return false end
    else intents[key]=intent end
    save(); nextRetry=0; fire(); return true
end
function Events:Decide(key, name, status)
    local e=events[key]
    if not active or not canEditEvent(e, identity) then return false end
    return applyDecision(e, key, name, status)
end

function Events:AddAssistant(key, name)
    local e = events[key]
    if not active or not canEditEvent(e, identity) or not isGuildMember(name) or name == identity then
        return false
    end
    local aRev = tonumber(e.assistantRev) or 0
    if aRev < 0 or aRev % 1 ~= 0 or aRev >= MAX_REV then return false end
    if type(e.assistants) ~= 'table' then e.assistants = {} end
    if e.assistants[name] then return true end
    if count(e.assistants) >= MAX_ASSISTANTS then return false end
    e.assistants[name] = true
    e.assistantRev = aRev + 1
    astDirty[key] = true
    save()
    fire()
    return true
end

function Events:RemoveAssistant(key, name)
    local e = events[key]
    if not active or not canEditEvent(e, identity) or type(e.assistants) ~= 'table' or not e.assistants[name] then
        return false
    end
    local aRev = tonumber(e.assistantRev) or 0
    if aRev < 0 or aRev % 1 ~= 0 or aRev >= MAX_REV then return false end
    e.assistants[name] = nil
    e.assistantRev = aRev + 1
    astDirty[key] = true
    save()
    fire()
    return true
end

function Events:GetAssistants(key)
    local e = events[key]
    local list = {}
    if type(e) == 'table' and type(e.assistants) == 'table' then
        for name, allowed in pairs(e.assistants) do
            if allowed == true and validText(name, 1, 128) and name ~= e.owner then
                list[#list + 1] = name
            end
        end
        table.sort(list)
    end
    return list
end

function Events:IsOwnerOnline(key)
    local e = events[key]
    return active and type(e) == 'table' and isGuildMemberOnline(e.owner) or false
end

function Events:RequestAssistantDescription(key, desc)
    local e = events[key]
    if not active or type(e) ~= 'table' or e.owner == identity or not canEditDescription(e, identity) then
        return false
    end
    if not validText(desc, 0, 400) then return false end
    local payload = codec._pack({e.owner, e.id, nextRequestID(), 'desc', desc})
    if #payload > 600 then return false end
    return comm:SendProtocol('CEVACT', payload) == true
end

function Events:RequestAssistantDecision(key, name, status)
    local e = events[key]
    if not active or type(e) ~= 'table' or e.owner == identity or not canManageSignups(e, identity) then
        return false
    end
    if not e.people[name] or name == e.owner or not statuses[status] or status == 'pending' then
        return false
    end
    if (status == 'accepted' or status == 'reserve') and not canDecideRole(name, e.people[name]) then
        return false
    end
    if status == 'accepted' and e.statuses[name] ~= 'accepted' and acceptedCount(e) >= e.size then
        return false
    end
    local payload = codec._pack({e.owner, e.id, nextRequestID(), 'decide', name, status})
    if #payload > 600 then return false end
    return comm:SendProtocol('CEVACT', payload) == true
end

function Events:GetReannounceRemaining(key)
    if not active or not storage or type(key) ~= 'string' or key == '' then return 0 end
    if type(storage.lastReannounce) ~= 'table' then return 0 end
    local last = tonumber(storage.lastReannounce[key])
    local now = GetServerTime()
    if not last or last > now + REANNOUNCE_DELAY or last + REANNOUNCE_DELAY <= now then
        storage.lastReannounce[key] = nil
        return 0
    end
    return math.max(0, math.ceil(last + REANNOUNCE_DELAY - now))
end

function Events:Reannounce(key)
    local e = events[key]
    if not active or not storage or not canReannounce(e, identity) then
        return false, 'forbidden', 0
    end
    local remaining = self:GetReannounceRemaining(key)
    if remaining > 0 then
        return false, 'cooldown', remaining
    end
    local ok, err = sendGuildAnnouncement(e.title, e.when, e.size, acceptedCount(e), e.staticOnly == true)
    if not ok then
        return false, err or 'chat_failed', 0
    end
    if type(storage.lastReannounce) ~= 'table' then storage.lastReannounce = {} end
    storage.lastReannounce[key] = GetServerTime()
    return true, nil, REANNOUNCE_DELAY
end

local function restoreAssistants(dst, src)
    local out = {}
    if type(src.assistants) == 'table' then
        local names = {}
        for name, allowed in pairs(src.assistants) do
            if allowed == true and validText(name, 1, 128) and name ~= dst.owner then
                names[#names + 1] = name
            end
        end
        table.sort(names)
        for i = 1, math.min(MAX_ASSISTANTS, #names) do
            out[names[i]] = true
        end
    end
    dst.assistants = out
    local aRev = tonumber(src.assistantRev)
    dst.assistantRev = (aRev and aRev % 1 == 0 and aRev >= 0 and aRev <= MAX_REV) and aRev or 0
end

local function connect()
    local name, guild = character(), type(GetGuildInfo)=='function' and GetGuildInfo('player')
    local realm = resolveRealm()
    invalidateRosterCache()
    if not name or not validText(guild,1,128) or not validRealm(realm) or not OldKraken.DB or type(OldKraken.DB.events)~='table' then
        active,identity,profile,storage=false,nil,nil,nil; events,directEvents,relayEvents,dirty,intents,newDirty,relayDirty,astDirty,metaDirty,pendingMeta={}, {}, {}, {}, {}, {}, {}, {}, {}, {}; assistantSeen,actRate={},{}; selected=nil
        if window and not OldKraken.UIHub then window:Hide() end
        return
    end
    local key=realm..'\001'..guild..'\001'..name
    if active and profile==key then return end
    local root=OldKraken.DB.events
    if root.guildCalendarV1 == nil then root.guildCalendarV1={} end
    if type(root.guildCalendarV1)~='table' then active=false; return end
    if root.guildCalendarV1[key] == nil then root.guildCalendarV1[key]={} end
    if type(root.guildCalendarV1[key])~='table' then active=false; return end
    active,identity,profile,storage=true,name,key,root.guildCalendarV1[key]
    if type(storage.cancelledSeen)~='table' then storage.cancelledSeen={} end
    if type(storage.relays)~='table' then storage.relays={} end
    if type(storage.lastReannounce)~='table' then storage.lastReannounce={} end
    for k,expiry in pairs(storage.cancelledSeen) do if type(expiry)~='number' or expiry<GetServerTime() then storage.cancelledSeen[k]=nil end end
    do
        local now = GetServerTime()
        for k, ts in pairs(storage.lastReannounce) do
            if type(k) ~= 'string' or type(ts) ~= 'number' or ts > now + REANNOUNCE_DELAY or ts + REANNOUNCE_DELAY <= now then
                storage.lastReannounce[k] = nil
            end
        end
    end
    events,directEvents,relayEvents,dirty,intents,newDirty,relayDirty,astDirty,metaDirty,pendingMeta={}, {}, {}, {}, {}, {}, {}, {}, {}, {}
    lastUiQuery = -30
    actRate = {}
    assistantSeen = {}
    if type(storage.assistantSeen) == 'table' then
        local now = GetServerTime()
        for k, ts in pairs(storage.assistantSeen) do
            if type(k) == 'string' and #k <= 320 and type(ts) == 'number' and now - ts <= ASSISTANT_SEEN_TTL then
                assistantSeen[k] = ts
            end
        end
        pruneAssistantSeen(now)
    end
    sequence=type(storage.sequence)=='number' and storage.sequence or 0
    if type(storage.owned)=='table' then
        for k,e in pairs(storage.owned) do
            if type(e)=='table' and e.owner==identity and type(e.people)=='table' then
                local ok,payload=pcall(encode,e); local recovered=false
                -- Recover cancellations saved by older builds just over the wire limit.
                if ok and e.cancelled and #payload>2560 and #payload<=2660 then
                    local copy={}; for field,value in pairs(e) do copy[field]=value end
                    copy.people={}; for person,role in pairs(e.people) do copy.people[person]=role end
                    copy.statuses={}; for person,status in pairs(type(e.statuses)=='table' and e.statuses or {}) do copy.statuses[person]=status end
                    local fitted,result=pcall(fitCancellation,copy)
                    if fitted and result then ok,payload=pcall(encode,copy); recovered=ok end
                end
                local valid=ok and decode(identity,payload)
                if valid and k==eventKey(identity,valid.id) then
                    valid.versions=type(e.versions)=='table' and e.versions or {}
                    restoreAssistants(valid, e)
                    restoreMeta(valid, e)
                    events[k]=valid; directEvents[k]=valid; dirty[k]=true
                    if valid.assistantRev > 0 or next(valid.assistants) ~= nil then astDirty[k] = true end
                    if not valid.cancelled and hasEventMeta(valid) then metaDirty[k] = true end
                    if recovered then storage.owned[k]=valid end
                end
            end
        end
    end
    if type(storage.observed)=='table' then
        for k,e in pairs(storage.observed) do
            if count(events)>=100 then break end
            if type(e)=='table' and e.owner~=identity and validText(e.owner,1,128) and type(e.people)=='table' then
                local ok,payload=pcall(encode,e)
                local valid=ok and decode(e.owner,payload)
                if valid and k==eventKey(valid.owner,valid.id) then
                    if e.relayed==true then
                        valid.relayed=true; valid.ownerRev=0; relayEvents[k]=valid
                        if not events[k] then events[k]=valid end
                        storage.relays[k]=storage.relays[k] or payload
                    else
                        restoreAssistants(valid, e)
                        restoreMeta(valid, e)
                        valid.ownerRev=valid.rev; directEvents[k]=valid; events[k]=valid
                    end
                end
            end
        end
    end
    for k,payload in pairs(storage.relays) do
        local e=type(payload)=='string' and decode(nil,payload,true)
        if not e or e.owner==identity or k~=eventKey(e.owner,e.id) then storage.relays[k]=nil
        else
            e.relayed=true; e.ownerRev=directEvents[k] and directEvents[k].rev or 0
            relayEvents[k]=e
            if not directEvents[k] then events[k]=e end
        end
    end
    if type(storage.intents)=='table' then
        for k,v in pairs(storage.intents) do
            if type(k)=='string' and #k<=193 and type(v)=='table' and (v.role=='leave' or roles[v.role]) and type(v.version)=='number' and v.version>0 and v.version<9000000000000000 then
                local att = (v.attendance == 'maybe' or v.attendance == 'late') and v.attendance or nil
                local note = v.role ~= 'leave' and trimNote(v.note) or ''
                intents[k]={role=v.role,version=v.version,attendance=att,note=note~='' and note or nil}
            end
        end
    end
    lastQuery, nextRetry = -60, 0
    if comm:SendProtocol('CEVQUERY','') then lastUiQuery = GetTime() end
    fire()
end
local frame=CreateFrame('Frame')
frame:RegisterEvent('PLAYER_LOGIN'); pcall(frame.RegisterEvent,frame,'PLAYER_ENTERING_WORLD'); pcall(frame.RegisterEvent,frame,'PLAYER_GUILD_UPDATE'); frame:RegisterEvent('GUILD_ROSTER_UPDATE'); frame:RegisterEvent('GROUP_ROSTER_UPDATE')
frame:SetScript('OnEvent',function(_,event)
    if event=='GUILD_ROSTER_UPDATE' or event=='PLAYER_GUILD_UPDATE' then invalidateRosterCache() end
    connect()
    if (event=='GUILD_ROSTER_UPDATE' or event=='GROUP_ROSTER_UPDATE') and window and window:IsShown() and refresh then refresh() end
end)
local EVENT_REMINDER_WINDOW = 15 * 60
local EVENT_REMINDER_INTERVAL = 30
local remindedEvents = {}
local nextReminderCheck = 0

local function checkEventReminders(serverNow, monoNow)
    if not active or not identity or type(events) ~= 'table' then return end
    if type(serverNow) ~= 'number' or serverNow <= 0 then return end
    if monoNow and monoNow < nextReminderCheck then return end
    if monoNow then nextReminderCheck = monoNow + EVENT_REMINDER_INTERVAL end
    for key, e in pairs(events) do
        if type(e) == 'table' and not e.cancelled and type(e.when) == 'number' then
            local remaining = e.when - serverNow
            if remaining > 0 and remaining <= EVENT_REMINDER_WINDOW then
                local st = type(e.people) == 'table' and e.people[identity] and ((type(e.statuses) == 'table' and e.statuses[identity]) or 'accepted') or nil
                if st == 'accepted' or st == 'reserve' then
                    local dedupKey = tostring(key) .. ':' .. tostring(e.when)
                    if not remindedEvents[dedupKey] then
                        remindedEvents[dedupKey] = true
                        local mins = math.max(1, math.ceil(remaining / 60))
                        OldKraken:Fire('GUILD_EVENTS_REMINDER', key, e, mins, st)
                    end
                end
            end
        end
    end
end

local function runEventsTick()
    if not active then connect(); return end
    local name,guild=character(),type(GetGuildInfo)=='function' and GetGuildInfo('player')
    local realm=resolveRealm()
    if name~=identity or not validText(guild,1,128) or not validRealm(realm) or (realm..'\001'..guild..'\001'..name)~=profile then active=false; connect(); return end
    local serverNow = GetServerTime()
    local removed = false
    for key,e in pairs(events) do
        if e.when < serverNow-172800 then
            local remKey = tostring(key) .. ':' .. tostring(e.when)
            remindedEvents[remKey] = nil
            events[key],directEvents[key],relayEvents[key],dirty[key],intents[key],newDirty[key],relayDirty[key],storage.relays[key]=nil,nil,nil,nil,nil,nil,nil,nil
            removed=true
        end
    end
    if removed then save(); fire() end
    local now=GetTime()
    checkEventReminders(serverNow, now)
    if now>=nextRetry then
        prunePendingMeta(GetServerTime())
        if comm:SendProtocol('CEVQUERY','') then nextRetry=now+180 end
        for key in pairs(intents) do
            local e=events[key]; local intent=intents[key]
            if e and e.owner~=identity then
                local fields={e.owner,e.id,intent.role,string.format('%.0f',intent.version)}
                local cap=codec:RoleCapabilityCode()
                if isLegacyOwner(e.owner) then
                    fields[5]=cap
                else
                    if (intent.attendance or intent.note) and comm.RequestRosterPresence and (not comm.GetRosterVersion or not comm:GetRosterVersion(e.owner)) then
                        comm:RequestRosterPresence()
                    end
                    if intent.attendance or intent.note then
                        fields[5]=cap or ''
                        fields[6]=intent.attendance or ''
                        if intent.note then fields[7]=intent.note end
                    elseif cap then
                        fields[5]=cap
                    end
                end
                comm:SendProtocol('CEVRSVP',codec._pack(fields))
            end
        end
    end
    local key=next(dirty)
    if key then
        local e=events[key]
        local created=e and tonumber(e.id:match('^(%d+)%-'))
        local announce=e and newDirty[key] and not e.cancelled and created and GetServerTime()-created<=120
        if not e or comm:SendProtocol(announce and 'CVNEW' or 'CEVENT',encode(e)) then dirty[key],newDirty[key]=nil,nil end
    end
    local mKey=next(metaDirty)
    if mKey then
        local e=events[mKey]
        if not e or e.owner~=identity or e.cancelled or (not hasEventMeta(e) and not e.metaNotify) or comm:SendProtocol('CEVMETA',encodeMeta(e)) then
            if e then e.metaNotify = nil end
            metaDirty[mKey]=nil
        end
    end
    local aKey=next(astDirty)
    if aKey then
        local e=events[aKey]
        if not e or e.owner~=identity or e.cancelled or comm:SendProtocol('CEVAST',encodeAssistants(e)) then astDirty[aKey]=nil end
    end
    local relayKey=next(relayDirty)
    if relayKey and #comm.queue<=8 then
        local payload=storage.relays[relayKey]
        if not payload or comm:SendProtocol('CVSTATE',payload) then relayDirty[relayKey]=nil end
    end
end
if C_Timer and C_Timer.NewTicker then
    C_Timer.NewTicker(3,function()
        local t0 = OldKraken and OldKraken.perfEnabled and type(debugprofilestop) == 'function' and debugprofilestop() or nil
        runEventsTick()
        if t0 and OldKraken.PerfRecord then OldKraken:PerfRecord('events.ticker', debugprofilestop() - t0) end
    end)
end

local function parseDate(day, month, year, hour, minute)
    if type(time) ~= 'function' or type(date) ~= 'function' then return nil end
    if not day or not month or not year or type(hour)~='number' or type(minute)~='number' or hour<0 or hour>23 or minute<0 or minute>59 then return nil end
    local ok,stamp=pcall(time,{year=year,month=month,day=day,hour=hour,min=minute,sec=0})
    if not ok or type(stamp)~='number' then return nil end
    local okDate,roundtrip=pcall(date,'*t',stamp)
    if not okDate or type(roundtrip)~='table' or roundtrip.year~=year or roundtrip.month~=month or roundtrip.day~=day or roundtrip.hour~=hour or roundtrip.min~=minute then return nil end
    return stamp
end
local function action(parent, label, x, y, width, callback, variant, opts)
    local b=CreateFrame('Button',nil,parent,'UIPanelButtonTemplate')
    opts = opts or {}
    OldKraken.UIStyle.Button(b, variant, opts)
    b:SetSize(width, opts.height or 24)
    b:SetPoint('TOPLEFT',parent,'TOPLEFT',x,y)
    b:SetText(label)
    b:SetScript('OnClick',callback)
    return b
end
local function field(parent, label, x, y, width, value)
    local caption=parent:CreateFontString(nil,'OVERLAY','GameFontNormalSmall'); caption:SetPoint('TOPLEFT',parent,'TOPLEFT',x,y); caption:SetText(label)
    local box=CreateFrame('EditBox',nil,parent,'InputBoxTemplate'); OldKraken.UIStyle.Input(box)
    box:SetPoint('TOPLEFT',parent,'TOPLEFT',x+4,y-18); box:SetSize(width,22); box:SetAutoFocus(false); box:SetText(value or '')
    box.label=caption; box:SetScript('OnEscapePressed',function(self) self:ClearFocus() end); return box
end
local function selectMenu(parent,name,x,y,width,values,labels,get,set,allowed,menuFont,opts)
    local f=CreateFrame('Frame',name,parent,'UIDropDownMenuTemplate')
    OldKraken.UIStyle.Dropdown(f, opts or {rounded = true})
    f:SetPoint('TOPLEFT',parent,'TOPLEFT',x-16,y+3); UIDropDownMenu_SetWidth(f,width-34); UIDropDownMenu_JustifyText(f,'LEFT')
    UIDropDownMenu_Initialize(f,function(_,level)
        for _,v in ipairs(values) do
            local value=v; local item=UIDropDownMenu_CreateInfo(); item.text=labels[value]; item.value=value; item.checked=get()==value; item.fontObject=menuFont
            item.disabled=allowed and not allowed(value) or false
            item.func=function() if allowed and not allowed(value) then return end; set(value); UIDropDownMenu_SetText(f,labels[value]) end; UIDropDownMenu_AddButton(item,level)
        end
    end)
    if menuFont and _G[name..'Text'] then _G[name..'Text']:SetFontObject(menuFont) end
    UIDropDownMenu_SetText(f,labels[get()]); return f
end
local function selectMinutes(parent,x,y,get,set)
    local f=CreateFrame('Frame','OldKrakenEventsMinute',parent,'UIDropDownMenuTemplate'); OldKraken.UIStyle.Dropdown(f)
    f:SetPoint('TOPLEFT',parent,'TOPLEFT',x-16,y+3); UIDropDownMenu_SetWidth(f,56); UIDropDownMenu_JustifyText(f,'LEFT')
    UIDropDownMenu_Initialize(f,function(_,level,menuValue)
        level=level or 1
        if level==1 then
            for start=0,45,15 do
                local item=UIDropDownMenu_CreateInfo(); item.text=string.format('%02d–%02d',start,start+14); item.hasArrow=true; item.notCheckable=true; item.value=start
                UIDropDownMenu_AddButton(item,level)
            end
        elseif level==2 then
            local list=_G.DropDownList2
            if list then
                if OldKraken.UIStyle.StyleDropDownList then OldKraken.UIStyle.StyleDropDownList(list) end
                if not list.oldKrakenMinuteHook then
                    list:HookScript('OnHide',function(self)
                        if self.oldKrakenMinuteStrata then self:SetFrameStrata(self.oldKrakenMinuteStrata); self.oldKrakenMinuteStrata=nil end
                    end)
                    list.oldKrakenMinuteHook=true
                end
                if not list.oldKrakenMinuteStrata then list.oldKrakenMinuteStrata=list:GetFrameStrata() end
                list:SetFrameStrata('FULLSCREEN_DIALOG')
            end
            local start=tonumber(menuValue or UIDROPDOWNMENU_MENU_VALUE)
            if not start then return end
            for minute=start,start+14 do
                local value=minute; local item=UIDropDownMenu_CreateInfo(); item.text=string.format('%02d',value); item.value=value; item.checked=get()==value
                item.func=function() set(value); UIDropDownMenu_SetText(f,string.format('%02d',value)) end
                UIDropDownMenu_AddButton(item,level)
            end
        end
    end)
    UIDropDownMenu_SetText(f,string.format('%02d',get())); return f
end
local function formatDayPrefixFromParts(d, m, y)
    if type(date) ~= 'function' or type(time) ~= 'function' or not d or not m or not y then return nil end
    local now = date('*t')
    if type(now) ~= 'table' then return nil end
    if now.day == d and now.month == m and now.year == y then return T('Сьогодні') end
    local todayMid = time({year = now.year, month = now.month, day = now.day, hour = 12})
    local tom = todayMid and date('*t', todayMid + 86400) or nil
    if type(tom) == 'table' and tom.day == d and tom.month == m and tom.year == y then return T('Завтра') end
    return nil
end
local function formatDayPrefix(ts)
    if type(date) ~= 'function' or type(ts) ~= 'number' then return '' end
    local dt = date('*t', ts)
    local rel = type(dt) == 'table' and formatDayPrefixFromParts(dt.day, dt.month, dt.year) or nil
    return rel or date('%d.%m', ts)
end
local function formatCountdown(whenTs)
    local now = type(GetServerTime) == 'function' and GetServerTime() or 0
    if now <= 0 or type(whenTs) ~= 'number' then return nil end
    local diff = whenTs - now
    if diff >= 0 then
        if diff < 60 then return T('зараз') end
        if diff < 3600 then return string.format(T('через %d хв'), math.floor(diff / 60)) end
        if diff < 86400 then
            local h = math.floor(diff / 3600)
            local m = math.floor((diff % 3600) / 60)
            return m >= 5 and string.format(T('через %d год %d хв'), h, m) or string.format(T('через %d год'), h)
        end
        return string.format(T('через %d дн.'), math.floor(diff / 86400))
    end
    local ago = -diff
    if ago < 3600 then return string.format(T('почалася %d хв тому'), math.max(1, math.floor(ago / 60))) end
    if ago < 86400 then return string.format(T('почалася %d год тому'), math.floor(ago / 3600)) end
    return T('минула')
end
local function datePicker(parent, onChanged)
    local chosen, month, year
    local caption=parent:CreateFontString(nil,'OVERLAY','GameFontNormalSmall')
    caption:SetPoint('TOPLEFT',parent,'TOPLEFT',424,-388); caption:SetText(T('Дата'))
    local muted=OldKraken.UIStyle.Colors and OldKraken.UIStyle.Colors.mutedText
    if muted then caption:SetTextColor(muted[1],muted[2],muted[3]) end
    local button=action(parent,T('Обрати дату'),586,-406,138,function() end,nil,{rounded=true,height=34})
    parent.dateButton=button; parent.dateCaption=caption
    local function syncQuickChips()
        if not parent.quickDateChips then return end
        local now = type(date) == 'function' and date('*t') or nil
        local todayTime = type(now) == 'table' and type(time) == 'function' and time({year=now.year, month=now.month, day=now.day, hour=12}) or nil
        local tomorrow = todayTime and date('*t', todayTime + 86400) or nil
        for _, chip in ipairs(parent.quickDateChips) do
            local target = chip.dayOffset == 0 and now or tomorrow
            local active = chosen and type(target) == 'table' and chosen.day == target.day and chosen.month == target.month and chosen.year == target.year
            if chip.SetActive then chip:SetActive(active == true) end
        end
    end
    local function pickOffset(dayOffset)
        local now = type(date) == 'function' and date('*t') or nil
        if type(now) ~= 'table' or type(time) ~= 'function' then return end
        local t = time({year=now.year, month=now.month, day=now.day, hour=12}) + dayOffset * 86400
        local target = date('*t', t)
        if type(target) ~= 'table' then return end
        chosen = {day = target.day, month = target.month, year = target.year}
        button:SetText(string.format('%02d.%02d', chosen.day, chosen.month))
        syncQuickChips()
        if onChanged then onChanged() end
    end
    parent.quickDateChips = {}
    local quickDefs = {{offset = 0, label = T('Сьогодні'), x = 424, w = 78}, {offset = 1, label = T('Завтра'), x = 508, w = 72}}
    for _, qd in ipairs(quickDefs) do
        local chip
        if OldKraken.UIStyle.Chip then
            chip = OldKraken.UIStyle.Chip(parent, qd.label, {width = qd.w, height = 34, fontSize = 11, rounded = true, center = true, selStyle = true, active = false})
            chip:SetPoint('TOPLEFT', parent, 'TOPLEFT', qd.x, -406)
        else
            chip = action(parent, qd.label, qd.x, -410, qd.w, function() end, nil, {rounded = true, height = 34})
            function chip:SetActive(a) self.active = a and true or false end
        end
        chip.dayOffset = qd.offset
        chip:SetScript('OnClick', function() pickOffset(qd.offset) end)
        parent.quickDateChips[#parent.quickDateChips + 1] = chip
    end
    local popup=CreateFrame('Frame',nil,parent,'BackdropTemplate')
    parent.datePopup=popup
    popup:SetSize(242,250); popup:SetPoint('BOTTOMLEFT',button,'TOPLEFT',0,4)
    popup:SetFrameLevel(parent:GetFrameLevel()+20); popup:EnableMouse(true)
    popup:SetBackdrop({bgFile='Interface\\Buttons\\WHITE8X8',edgeFile='Interface\\Buttons\\WHITE8X8',edgeSize=1})
    popup:SetBackdropColor(0.07,0.08,0.09,1); popup:SetBackdropBorderColor(0.3,0.35,0.4,1)
    local months={T('Січень'),T('Лютий'),T('Березень'),T('Квітень'),T('Травень'),T('Червень'),T('Липень'),T('Серпень'),T('Вересень'),T('Жовтень'),T('Листопад'),T('Грудень')}
    local title=popup:CreateFontString(nil,'OVERLAY','GameFontNormal'); title:SetPoint('TOP',popup,'TOP',0,-12)
    local cells={}
    local function render()
        title:SetText(months[month]..' '..year)
        local first=type(date)=='function' and type(time)=='function' and date('*t',time({year=year,month=month,day=1,hour=12})) or nil
        if type(first)~='table' then return end
        local following=month==12 and 1 or month+1
        local followingYear=month==12 and year+1 or year
        local lastDt=date('*t',time({year=followingYear,month=following,day=1,hour=12})-86400)
        local last=type(lastDt)=='table' and lastDt.day or 31
        local offset=(first.wday+5)%7
        local today = type(date) == 'function' and date('*t') or nil
        local todayMid = type(today) == 'table' and type(time) == 'function' and time({year=today.year, month=today.month, day=today.day, hour=12}) or nil
        for i,cell in ipairs(cells) do
            local day=i-offset
            if day>0 and day<=last then
                cell.day=day; cell:SetText(day); cell:Show()
                local isToday = type(today) == 'table' and today.day == day and today.month == month and today.year == year
                local cellMid = type(time) == 'function' and time({year=year, month=month, day=day, hour=12}) or nil
                local isPast = todayMid and cellMid and cellMid < todayMid
                if cell.SetEnabled then cell:SetEnabled(not isPast) end
                if cell.SetAlpha then cell:SetAlpha(isPast and 0.45 or 1) end
                local fs = type(cell.GetFontString) == 'function' and cell:GetFontString()
                if type(fs) == 'table' and fs.SetTextColor then
                    if isToday then fs:SetTextColor(0.88, 0.69, 0.32) else fs:SetTextColor(0.92, 0.94, 0.97) end
                end
                if chosen and chosen.day==day and chosen.month==month and chosen.year==year then cell:LockHighlight() else cell:UnlockHighlight() end
            else cell.day=nil; cell:UnlockHighlight(); cell:Hide() end
        end
    end
    action(popup,'‹',8,-7,30,function() month=month-1; if month==0 then month=12; year=year-1 end; render() end)
    action(popup,'›',204,-7,30,function() month=month+1; if month==13 then month=1; year=year+1 end; render() end)
    for i,label in ipairs({T('Пн'),T('Вт'),T('Ср'),T('Чт'),T('Пт'),T('Сб'),T('Нд')}) do
        local text=popup:CreateFontString(nil,'OVERLAY','GameFontNormalSmall'); text:SetPoint('TOPLEFT',popup,'TOPLEFT',11+(i-1)*32,-40); text:SetWidth(30); text:SetText(label)
    end
    for i=1,42 do
        local cell=action(popup,'',8+((i-1)%7)*32,-60-math.floor((i-1)/7)*30,30,function(self)
            chosen={day=self.day,month=month,year=year}; button:SetText(string.format('%02d.%02d',chosen.day,chosen.month)); popup:Hide()
            syncQuickChips()
            if onChanged then onChanged() end
        end)
        cells[i]=cell
    end
    button:SetScript('OnClick',function()
        if popup:IsShown() then popup:Hide(); return end
        local current=chosen or (type(date)=='function' and date('*t') or nil)
        if type(current)~='table' then return end
        month,year=current.month,current.year; render(); popup:Show()
    end)
    popup:Hide()
    parent:HookScript('OnHide',function() popup:Hide() end)
    return function() return chosen end, function(d, m, y)
        if d and m and y then
            chosen = {day = d, month = m, year = y}
            button:SetText(string.format('%02d.%02d', d, m))
        else
            chosen = nil
            button:SetText(T('Обрати дату'))
        end
        syncQuickChips()
        if onChanged then onChanged() end
    end
end
local function iconAction(button,row,x,texture,hint)
    button:ClearAllPoints(); button:SetPoint('TOPLEFT',row,'TOPLEFT',x,-4); button:SetSize(24,24); button:SetText('')
    if texture then
        button.art=button:CreateTexture(nil,'ARTWORK'); button.art:SetSize(16,16); button.art:SetPoint('CENTER',button,'CENTER',0,0)
        button.art:SetTexture(texture)
    end
    button:SetScript('OnEnter',function(self)
        if GameTooltip then GameTooltip:SetOwner(self,'ANCHOR_RIGHT'); GameTooltip:SetText(hint); GameTooltip:AddLine(row.member or '',1,1,1); GameTooltip:Show() end
    end)
    button:SetScript('OnLeave',function() if GameTooltip then GameTooltip:Hide() end end)
end
local function readableFont(text,size)
    local font = OldKraken.UIStyle and OldKraken.UIStyle.FontPath and OldKraken.UIStyle.FontPath() or (type(text.GetFont)=='function' and text:GetFont() or nil)
    if type(font)~='string' or font=='' then font=STANDARD_TEXT_FONT or 'Fonts\\FRIZQT__.TTF' end
    text:SetFont(font,size,'')
    text:SetShadowColor(0,0,0,0.5); text:SetShadowOffset(1,-1)
end
local function largeRoleIcon(role,size)
    return ((catalog.roleIcons[role] or ''):gsub(':16:16:',':'..size..':'..size..':',1))
end
local function roleColumnText(e,classes,role)
    local count,extra=0,0
    for name,memberRole in pairs(e.people) do
        if memberRole==role then
            local st=e.statuses[name] or 'accepted'
            if st=='accepted' then count=count+1
            elseif st=='reserve' or st=='pending' then extra=extra+1 end
        end
    end
    local labels={tank=T('Танки'),healer=T('Лікарі'),dps='DPS',flex=T('Інші')}
    local extraStr = extra > 0 and (' |cff8fa0b5+' .. extra .. '|r') or ''
    return '|c'..roleColors[role]..labels[role]..' ('..count..')|r'..extraStr,count+extra
end
refresh=function()
    if not window then return end
    window.eventsTab:SetEnabled(window.creationMode)
    window.createTab:SetEnabled(not window.creationMode)
    if window.tabBar and window.tabBar.SetActive then
        window.tabBar:SetActive(window.creationMode and 'create' or 'events')
    end
    if window.detailPanel then window.detailPanel:SetShown(not window.creationMode) end
    local alertsOn = Events:AlertsEnabled()
    window.alertButton:SetText(alertsOn and T('Сповіщення: увімк.') or T('Сповіщення: вимк.'))
    if window.alertDot then
        local c = OldKraken.UIStyle.Colors and (alertsOn and OldKraken.UIStyle.Colors.success or OldKraken.UIStyle.Colors.neutral) or {0.41, 0.86, 0.55, 1}
        window.alertDot:SetColorTexture(c[1], c[2], c[3], 1)
    end
    for _,control in ipairs(window.formControls) do control:SetShown(window.creationMode) end
    if window.descriptionHint then
        local focused = window.description and type(window.description.HasFocus) == 'function' and window.description:HasFocus()
        window.descriptionHint:SetShown(window.creationMode and not focused and (window.description:GetText() or '') == '')
    end
    if window.creationMode then
        for _,control in ipairs(window.viewControls) do control:Hide() end
        for _,row in ipairs(rows) do row:Hide() end
        if window.SyncAutoTitle then window:SyncAutoTitle() end
        if window.UpdateSummary then window:UpdateSummary() end
        if catalog[currentKind] then window:ShowActivityCards() else window.activityCards:Hide() end
        if window.ShowActivity then window:ShowActivity() end
        return
    end
    for _,control in ipairs(window.viewControls) do control:Show() end
    if window.datePopup then window.datePopup:Hide() end
    window.activityCards:Hide()
    local list={}
    local liveSet={}
    for key,e in pairs(events) do if not e.cancelled and e.when>=GetServerTime()-172800 then list[#list+1]={key=key,event=e}; liveSet[key]=true end end
    table.sort(list,function(a,b) if a.event.when~=b.event.when then return a.event.when<b.event.when end return a.key<b.key end)
    if #list > 0 then
        if not selected or not liveSet[selected] then selected = list[1].key end
    else
        selected = nil
    end
    if window.detailPanel then window.detailPanel:SetShown(selected ~= nil) end
    if window.detailsScroll then window.detailsScroll:SetShown(selected ~= nil) end
    local pageCount=math.max(1,math.ceil(#list/EVENTS_PER_PAGE))
    page=math.max(1,math.min(page,pageCount))
    window.visible=list
    window.pageLabel:SetText(page..' / '..pageCount)
    window.pageLabel:SetShown(pageCount>1)
    window.previousPage:SetShown(pageCount>1)
    window.nextPage:SetShown(pageCount>1)
    window.empty:SetShown(#list==0)
    window.emptyAction:SetShown(#list==0)
    for i,row in ipairs(rows) do
        local entry=list[(page-1)*EVENTS_PER_PAGE+i]
        if entry then
            local e=entry.event
            catalog.SetArtwork(row.art,e.activity)
            row.title:SetText(displayEventTitle(e))
            local resCount = statusCount(e, 'reserve')
            local metaSuffix = resCount > 0 and (' |cff66b3ff(+' .. resCount .. ' ' .. T('рез.') .. ')|r') or ''
            local staticBadge = e.staticOnly == true and (' · |cffffc36b' .. T('Статик') .. '|r') or ''
            row.meta:SetText((kinds[e.kind] or e.kind)..' · '..acceptedCount(e)..'/'..e.size..metaSuffix..staticBadge)
            if row.myBadge then
                if e.owner == identity then
                    row.myBadge:SetText('|cff9eb5ff' .. T('Автор') .. '|r')
                    row.myBadge:Show()
                elseif e.people[identity] and e.statuses[identity] ~= 'rejected' then
                    row.myBadge:SetText('|cff69dc8c' .. T('Ви записані') .. '|r')
                    row.myBadge:Show()
                else
                    row.myBadge:Hide()
                end
            end
            if row.date then row.date:SetText(formatDayPrefix(e.when)..' '..date('%H:%M',e.when)) end
            if OldKraken.UIStyle.ApplySelection then OldKraken.UIStyle.ApplySelection(row, selected==entry.key) end
            if selected==entry.key then row:LockHighlight() else row:UnlockHighlight() end
            row:Show(); row.delete:SetShown(e.owner==identity)
            if row.delete.SetAlpha then row.delete:SetAlpha(0) end
        else row:UnlockHighlight(); if row.myBadge then row.myBadge:Hide() end; row.delete:Hide(); row:Hide() end
    end
    local e=selected and events[selected]
    for _,row in ipairs(window.signupRows) do row:Hide() end
    if e and not e.cancelled then
        local classes=participantClasses()
        if window.filterEvent~=selected then
            window.filterEvent=selected; window.roleFilter=false
            if window.detailsScroll and window.detailsScroll.SetVerticalScroll then window.detailsScroll:SetVerticalScroll(0) end
            if window.ResetSignupDraft then window.ResetSignupDraft() end
        end
        local names={}; for name,role in pairs(e.people) do
            if not window.roleFilter or role==window.roleFilter then names[#names+1]=name end
        end; table.sort(names)
        local pending=intents[selected]
        local lines={}
        for _,name in ipairs(names) do
            local role=e.people[name]
            lines[#lines+1]=participantLabel(name,role,e.statuses[name],classes)
        end
        local own=e.owner==identity
        local evTitle = displayEventTitle(e)
        window.detailsTitle:SetText(evTitle); window.detailsTitle:Show()
        if window.duplicate then window.duplicate:Show() end
        window.details:ClearAllPoints(); window.details:SetPoint('TOPLEFT',window.detailsTitle,'BOTTOMLEFT',0,-8)
        local description=e.description~='' and (T('\n\n|cff9ba9bcОпис:|r\n')..e.description) or ''
        local actName = e.activity~='' and (activityLabels[e.activity] or e.activity) or nil
        local activity=kinds[e.kind]..((actName and actName~=evTitle) and (' · '..actName) or '')
        local astList = Events:GetAssistants(selected)
        local astColored = {}
        for i = 1, #astList do astColored[i] = participantName(astList[i], classes) end
        local assistantsLine = #astColored > 0 and (T('\n|cff9ba9bcАсистенти:|r ') .. table.concat(astColored, ', ')) or ''
        local countdown = formatCountdown(e.when)
        local dayLabel = formatDayPrefix(e.when)
        local isRelDay = dayLabel == T('Сьогодні') or dayLabel == T('Завтра')
        local dateFormatted = (isRelDay and (dayLabel .. ', ') or '') .. date('%d.%m.%Y %H:%M', e.when)
        local countdownSuffix = countdown and ('  |cff8fa0b5(' .. countdown .. ')|r') or ''
        local resCount, pendCount = statusCount(e, 'reserve'), statusCount(e, 'pending')
        local extraParts = {}
        if resCount > 0 then extraParts[#extraParts + 1] = '|cff66b3ff+' .. resCount .. ' ' .. T('резерв') .. '|r' end
        if pendCount > 0 then extraParts[#extraParts + 1] = '|cffffc36b+' .. pendCount .. ' ' .. T('очікує') .. '|r' end
        local acceptedExtra = #extraParts > 0 and (' (' .. table.concat(extraParts, ', ') .. ')') or ''
        local blockedByStatic = e.staticOnly == true and not isAllowedInStaticEvent(e, identity)
        local staticAccessLine = e.staticOnly == true and T('\n|cff9ba9bcДоступ:|r |cffffc36bТільки для статика|r') or ''
        local staticBlockedLine = blockedByStatic and T('\n|cffffc36bЗапис закрито: подія лише для учасників статика.|r') or ''
        window.details:SetText(T('|cff9ba9bcПодія:|r ')..activity..T('\n|cff9ba9bcДата:|r |cffffd35a')..dateFormatted..'|r'..countdownSuffix..T('\n|cff9ba9bcАвтор:|r |cff9bcaff')..e.owner..T('|r\n|cff9ba9bcПрийнято:|r |cff69dc8c')..acceptedCount(e)..'/'..e.size..'|r'..acceptedExtra..assistantsLine..staticAccessLine..(e.relayed and T('\n|cffffc36bСтан отримано через гільдію|r') or '')..description..staticBlockedLine..(pending and T('\n\n|cffffc36bОчікується доставка автору|r') or ''))

        if window.detailsDivider then
            window.detailsDivider:ClearAllPoints()
            window.detailsDivider:SetPoint('TOPLEFT',window.details,'BOTTOMLEFT',0,-12)
            window.detailsDivider:SetPoint('TOPRIGHT',window.detailsContent,'TOPRIGHT',0,-12)
            window.detailsDivider:Show()
        end

        window.roleSummary:ClearAllPoints()
        if window.detailsDivider then
            window.roleSummary:SetPoint('TOPLEFT',window.detailsDivider,'BOTTOMLEFT',0,-12)
        else
            window.roleSummary:SetPoint('TOPLEFT',window.details,'BOTTOMLEFT',0,-14)
        end
        window.roleSummary:SetText(T('Склад за ролями')..'  |cff7d8796'..T('· клік фільтрує')..'|r'); window.roleSummary:Show()
        local columnHeight=0
        for i,role in ipairs({'tank','healer','dps'}) do
            local column=window.roleColumns[i]
            column:ClearAllPoints(); column:SetPoint('TOPLEFT',window.roleSummary,'BOTTOMLEFT',(i-1)*window.detailsWidth/3+18,-8)
            local text=roleColumnText(e,classes,role)
            column:SetText(text); column:Show()
            local button=window.roleButtons[i]
            button:SetSize(window.detailsWidth/3-4,math.max(24,column:GetStringHeight()+8))
            button:SetShown(true)
            if window.roleFilter==role then button:LockHighlight() else button:UnlockHighlight() end
            if button.activeBg then button.activeBg:SetShown(window.roleFilter == role) end
            if button.activeLine then button.activeLine:SetShown(window.roleFilter == role) end
            columnHeight=math.max(columnHeight,column:GetStringHeight())
        end
        local flexText,flexCount=roleColumnText(e,classes,'flex')
        window.roleFlex:ClearAllPoints(); window.roleFlex:SetPoint('TOPLEFT',window.roleSummary,'BOTTOMLEFT',18,-columnHeight-16)
        window.roleFlex:SetText(flexText); window.roleFlex:SetShown(flexCount>0)
        window.flexButton:SetShown(flexCount>0); window.flexButton:SetHeight(math.max(24,window.roleFlex:GetStringHeight()+8))
        local summaryHeight=columnHeight+16+(flexCount>0 and window.roleFlex:GetStringHeight()+8 or 0)

        if window.participantsDivider then
            window.participantsDivider:ClearAllPoints()
            window.participantsDivider:SetPoint('TOPLEFT',window.roleSummary,'BOTTOMLEFT',0,-summaryHeight-10)
            window.participantsDivider:SetPoint('TOPRIGHT',window.detailsContent,'TOPRIGHT',0,-summaryHeight-10)
            window.participantsDivider:Show()
        end

        window.participantHeader:ClearAllPoints()
        if window.participantsDivider then
            window.participantHeader:SetPoint('TOPLEFT',window.participantsDivider,'BOTTOMLEFT',0,-12)
        else
            window.participantHeader:SetPoint('TOPLEFT',window.roleSummary,'BOTTOMLEFT',0,-summaryHeight-14)
        end
        window.participantHeader:SetText(T('Заявки та учасники')..(window.roleFilter and (' · '..roles[window.roleFilter]) or T(' · усі'))); window.participantHeader:Show()
        local height=window.detailsTitle:GetStringHeight()+8+window.details:GetStringHeight()+(window.detailsDivider and 24 or 14)+window.roleSummary:GetStringHeight()+summaryHeight+(window.participantsDivider and 24 or 14)+window.participantHeader:GetStringHeight()+8
        local isAssistant = not own and not e.cancelled and not e.relayed and type(e.assistants) == 'table' and e.assistants[identity] == true
        local ownerOnline = isGuildMemberOnline(e.owner)
        do
            for i,name in ipairs(names) do
                local row=window.signupRows[i]
                if not row then
                    row=CreateFrame('Frame',nil,window.detailsContent); row:SetSize(window.detailsWidth-16,32)
                    row.label=row:CreateFontString(nil,'OVERLAY','GameFontHighlight'); row.label:SetPoint('TOPLEFT',row,'TOPLEFT',0,0); row.label:SetSize(window.detailsWidth-260,26); row.label:SetJustifyH('LEFT'); row.label:SetWordWrap(false); readableFont(row.label,14)
                    row.noteBtn=CreateFrame('Button',nil,row); row.noteBtn:SetSize(18,18); row.noteBtn:SetPoint('TOPLEFT',row,'TOPLEFT',window.detailsWidth-256,-5)
                    OldKraken.UIStyle.Button(row.noteBtn, nil, {rounded=true, capWidth=4, height=18})
                    local noteGold = (OldKraken.UIStyle.Colors and OldKraken.UIStyle.Colors.brandGold) or {0.88, 0.69, 0.32}
                    row.noteBtn.noteLines = {}
                    for lineIdx, lineW in ipairs({8, 8, 5}) do
                        local ln = row.noteBtn:CreateTexture(nil, 'ARTWORK')
                        ln:SetSize(lineW, 1)
                        ln:SetPoint('TOPLEFT', row.noteBtn, 'TOPLEFT', 5, -4 - (lineIdx - 1) * 4)
                        if ln.SetColorTexture then ln:SetColorTexture(noteGold[1], noteGold[2], noteGold[3], 0.95) end
                        row.noteBtn.noteLines[lineIdx] = ln
                    end
                    local lateColor = {0.96, 0.72, 0.28, 0.98}
                    local lateParts = {}
                    local dial = row.noteBtn:CreateTexture(nil, 'ARTWORK')
                    dial:SetSize(12, 12)
                    dial:SetPoint('CENTER', row.noteBtn, 'CENTER', 0, 0)
                    dial:SetTexture('Interface\\AddOns\\' .. OldKraken.name .. '\\Media\\PillRing.tga')
                    if dial.SetVertexColor then dial:SetVertexColor(unpack(lateColor)) end
                    dial:Hide()
                    lateParts[1] = dial
                    local function addLateHand(w, h, px, py)
                        local t = row.noteBtn:CreateTexture(nil, 'ARTWORK')
                        t:SetSize(w, h)
                        t:SetPoint('CENTER', row.noteBtn, 'CENTER', px, py)
                        if t.SetColorTexture then t:SetColorTexture(unpack(lateColor)) end
                        t:Hide()
                        lateParts[#lateParts + 1] = t
                    end
                    addLateHand(1, 4, 0, 1.5)
                    addLateHand(3, 1, 1, 0)
                    row.noteBtn.lateParts = lateParts
                    local maybeGlyph = row.noteBtn:CreateFontString(nil, 'OVERLAY', 'GameFontNormalSmall')
                    maybeGlyph:SetPoint('CENTER', row.noteBtn, 'CENTER', 1, 0)
                    if maybeGlyph.SetJustifyH then maybeGlyph:SetJustifyH('CENTER') end
                    if maybeGlyph.SetJustifyV then maybeGlyph:SetJustifyV('MIDDLE') end
                    maybeGlyph:SetText('?')
                    maybeGlyph:SetTextColor(noteGold[1], noteGold[2], noteGold[3], 0.98)
                    readableFont(maybeGlyph, 12)
                    maybeGlyph:Hide()
                    row.noteBtn.maybeGlyph = maybeGlyph
                    local noteDotBg = row.noteBtn:CreateTexture(nil, 'OVERLAY', nil, 1)
                    noteDotBg:SetSize(7, 7)
                    noteDotBg:SetPoint('TOPRIGHT', row.noteBtn, 'TOPRIGHT', 1, 1)
                    if noteDotBg.SetColorTexture then noteDotBg:SetColorTexture(0.03, 0.04, 0.06, 0.95) end
                    noteDotBg:Hide()
                    row.noteBtn.noteDotBg = noteDotBg
                    local noteDot = row.noteBtn:CreateTexture(nil, 'OVERLAY', nil, 2)
                    noteDot:SetSize(5, 5)
                    noteDot:SetPoint('CENTER', noteDotBg, 'CENTER', 0, 0)
                    if noteDot.SetColorTexture then noteDot:SetColorTexture(0.24, 0.88, 0.82, 1) end
                    noteDot:Hide()
                    row.noteBtn.noteDot = noteDot
                    row.noteBtn:SetScript('OnEnter',function(self)
                        if GameTooltip and self.tooltipName then
                            GameTooltip:SetOwner(self:GetParent() or self,'ANCHOR_LEFT',-6,0)
                            GameTooltip:SetText(self.tooltipName)
                            if self.tooltipAtt or (self.tooltipNote and self.tooltipNote ~= '') then
                                GameTooltip:AddLine(' ')
                            end
                            if self.tooltipAtt then GameTooltip:AddLine(self.tooltipAtt,1,0.78,0.42,true) end
                            if self.tooltipNote and self.tooltipNote ~= '' then GameTooltip:AddLine('|cff9aa4b2'..T('Нотатка: ')..'|r'..self.tooltipNote,1,1,1,true) end
                            GameTooltip:Show()
                        end
                    end)
                    row.noteBtn:SetScript('OnLeave',function() if GameTooltip then GameTooltip:Hide() end end)
                    row.noteBtn:Hide()
                    row.roleStatus=row:CreateFontString(nil,'OVERLAY','GameFontHighlight'); row.roleStatus:SetPoint('TOPLEFT',row,'TOPLEFT',window.detailsWidth-232,-6); row.roleStatus:SetSize(24,20); row.roleStatus:SetJustifyH('LEFT'); row.roleStatus:SetWordWrap(false)
                    row.hover=CreateFrame('Frame',nil,row); row.hover:SetPoint('TOPLEFT'); row.hover:SetSize(window.detailsWidth-258,30); row.hover:EnableMouse(true)
                    row.hover:SetScript('OnEnter',function(self)
                        if GameTooltip and self.tooltipName then
                            GameTooltip:SetOwner(self,'ANCHOR_LEFT',-6,0)
                            GameTooltip:SetText(self.tooltipName)
                            if self.tooltipStatus then GameTooltip:AddLine(self.tooltipStatus,1,1,1,true) end
                            if self.tooltipAtt or (self.tooltipNote and self.tooltipNote ~= '') or (self.tooltipSpec and self.tooltipSpec ~= '') then
                                GameTooltip:AddLine(' ')
                            end
                            if self.tooltipAtt then GameTooltip:AddLine(self.tooltipAtt,1,0.78,0.42,true) end
                            if self.tooltipNote and self.tooltipNote ~= '' then GameTooltip:AddLine('|cff9aa4b2'..T('Нотатка: ')..'|r'..self.tooltipNote,1,1,1,true) end
                            if self.tooltipSpec and self.tooltipSpec ~= '' then GameTooltip:AddLine('|cff9aa4b2'..T('Спеціалізація: ')..'|r'..self.tooltipSpec,0.85,0.89,0.95,true) end
                            GameTooltip:Show()
                        end
                    end)
                    row.hover:SetScript('OnLeave',function() if GameTooltip then GameTooltip:Hide() end end)
                    row.accept=action(row,T('Прийняти'),0,-40,24,function(self)
                        local target = self:GetParent().member
                        local ev = selected and events[selected]
                        if ev and ev.owner == identity then
                            if not Events:Decide(selected,target,'accepted') then chatError(T('Old Kraken: не вдалося прийняти учасника; перевірте вільні місця.')) end
                        elseif not Events:RequestAssistantDecision(selected, target, 'accepted') then
                            chatError(T('Old Kraken: не вдалося надіслати дію автору події; перевірте, чи автор онлайн.'))
                        end
                    end,nil,{rounded=true,capWidth=6,height=24})
                    row.reserve=action(row,T('Резерв'),100,-40,24,function(self)
                        local target = self:GetParent().member
                        local ev = selected and events[selected]
                        if ev and ev.owner == identity then
                            Events:Decide(selected,target,'reserve')
                        elseif not Events:RequestAssistantDecision(selected, target, 'reserve') then
                            chatError(T('Old Kraken: не вдалося надіслати дію автору події; перевірте, чи автор онлайн.'))
                        end
                    end,nil,{rounded=true,capWidth=6,height=24})
                    row.reject=action(row,T('Відхилити'),200,-40,24,function(self)
                        local target = self:GetParent().member
                        local ev = selected and events[selected]
                        if ev and ev.owner == identity then
                            Events:Decide(selected,target,'rejected')
                        elseif not Events:RequestAssistantDecision(selected, target, 'rejected') then
                            chatError(T('Old Kraken: не вдалося надіслати дію автору події; перевірте, чи автор онлайн.'))
                        end
                    end,nil,{rounded=true,capWidth=6,height=24})
                    row.invite=action(row,T('Інвайт у рейд'),0,-68,24,function(self) Events:InviteMember(selected,self:GetParent().member) end,'primary',{rounded=true,capWidth=6,height=24})
                    local left=window.detailsWidth-128
                    iconAction(row.accept,row,left,'Interface\\RaidFrame\\ReadyCheck-Ready',T('Прийняти учасника'))
                    iconAction(row.reserve,row,left+28,'Interface\\RaidFrame\\ReadyCheck-Waiting',T('Перевести в резерв'))
                    iconAction(row.reject,row,left+56,'Interface\\RaidFrame\\ReadyCheck-NotReady',T('Відхилити заявку'))
                    iconAction(row.invite,row,left+84,nil,T('Запросити в рейд'))
                    local plusColor = (OldKraken.UIStyle.Colors and OldKraken.UIStyle.Colors.white) or {1, 1, 1, 1}
                    local plusH = row.invite:CreateTexture(nil,'ARTWORK')
                    plusH:SetSize(10,2); plusH:SetPoint('CENTER',row.invite,'CENTER',0,0)
                    plusH:SetColorTexture(plusColor[1],plusColor[2],plusColor[3],1)
                    local plusV = row.invite:CreateTexture(nil,'ARTWORK')
                    plusV:SetSize(2,10); plusV:SetPoint('CENTER',row.invite,'CENTER',0,0)
                    plusV:SetColorTexture(plusColor[1],plusColor[2],plusColor[3],1)
                    row.stateText=row:CreateFontString(nil,'OVERLAY','GameFontHighlightSmall')
                    row.stateText:SetPoint('TOPLEFT',row,'TOPLEFT',window.detailsWidth-202,-5); row.stateText:SetSize(70,20); row.stateText:SetJustifyH('LEFT'); row.stateText:SetWordWrap(false); readableFont(row.stateText,12)
                    window.signupRows[i]=row
                end
                row.member=name; row:ClearAllPoints(); row:SetPoint('TOPLEFT',window.detailsContent,'TOPLEFT',0,-height-(i-1)*32)
                local role=e.people[name]
                local st=e.statuses[name] or 'accepted'
                local att = (type(e.attendance) == 'table' and e.attendance[name]) or nil
                local note = (type(e.notes) == 'table' and e.notes[name]) or ''
                local showNote = note ~= '' or att == 'maybe' or att == 'late'
                row.label:SetWidth(showNote and (window.detailsWidth - 258) or (window.detailsWidth - 236))
                row.label:SetText(participantName(name,classes)); row.roleStatus:SetText(largeRoleIcon(role,18))
                if row.noteBtn then
                    row.noteBtn.tooltipName = participantName(name,classes)
                    row.noteBtn.tooltipAtt = att == 'maybe' and T('Можливо') or (att == 'late' and T('Спізнюсь') or nil)
                    row.noteBtn.tooltipNote = note
                    local isLate = att == 'late'
                    local isMaybe = att == 'maybe'
                    local isPlainNote = not isLate and not isMaybe and note ~= ''
                    if row.noteBtn.noteLines then
                        for _, ln in ipairs(row.noteBtn.noteLines) do ln:SetShown(isPlainNote) end
                    end
                    if row.noteBtn.lateParts then
                        for _, p in ipairs(row.noteBtn.lateParts) do p:SetShown(isLate) end
                    end
                    if row.noteBtn.maybeGlyph then row.noteBtn.maybeGlyph:SetShown(isMaybe) end
                    local hasCornerDot = (isLate or isMaybe) and note ~= ''
                    if row.noteBtn.noteDotBg then row.noteBtn.noteDotBg:SetShown(hasCornerDot) end
                    if row.noteBtn.noteDot then row.noteBtn.noteDot:SetShown(hasCornerDot) end
                    row.noteBtn:SetShown(showNote)
                end
                local tint=statusColors[st] or statusColors.pending
                row.stateText:SetText('|c'..tint..(statuses[st] or st)..'|r')
                local specText=memberSpecText(name)
                row.hover.tooltipName=participantName(name,classes)
                row.hover.tooltipStatus=participantRoleStatus(role,e.statuses[name])
                row.hover.tooltipAtt=att == 'maybe' and T('Можливо') or (att == 'late' and T('Спізнюсь') or nil)
                row.hover.tooltipNote=note
                row.hover.tooltipSpec=specText
                local canModerateRow = (own or isAssistant) and name ~= e.owner and name ~= identity
                local canInteractRow = own or (isAssistant and ownerOnline)
                row.invite:SetShown(own and e.kind=='raid' and name~=identity and e.statuses[name]=='accepted')
                row.accept:SetEnabled(canInteractRow and canDecideRole(name,role))
                row.reserve:SetEnabled(canInteractRow and canDecideRole(name,role))
                row.reject:SetEnabled(canInteractRow)
                row.accept:SetShown(canModerateRow); row.reserve:SetShown(canModerateRow); row.reject:SetShown(canModerateRow); row:Show()
            end
            height=height+#names*32
        end
        window.detailsContent:SetHeight(math.max(250, height + 8))
        window.inviteAll:SetShown(own and e.kind=='raid')
        if own and e.kind == 'raid' then
            window.inviteAll:SetText(window.roleFilter and (T('Запросити: ') .. (roles[window.roleFilter] or window.roleFilter)) or T('Запросити всіх у рейд'))
        end
        if window.edit then
            local canEdit = canEditEvent(e, identity)
            window.edit:SetShown(canEdit)
            if canEdit and window.editBaseX and window.editY then
                window.edit:ClearAllPoints()
                window.edit:SetPoint('TOPLEFT', window, 'TOPLEFT', (own and e.kind == 'raid') and (window.editBaseX - 188) or window.editBaseX, window.editY)
            end
        end
        if window.assistantsBtn then
            local canManageAst = canEditEvent(e, identity)
            window.assistantsBtn:SetShown(canManageAst)
            if canManageAst and window.editBaseX and window.editY then
                window.assistantsBtn:ClearAllPoints()
                window.assistantsBtn:SetPoint('TOPLEFT', window, 'TOPLEFT', ((own and e.kind == 'raid') and (window.editBaseX - 188) or window.editBaseX) - 108, window.editY)
            elseif window.assistantsPanel then
                window.assistantsPanel:Hide()
            end
            if window.assistantsPanel and window.assistantsPanel:IsShown() and window.RefreshAssistantsPanel then
                window:RefreshAssistantsPanel()
            end
        end
        if window.editDesc then
            window.editDesc:SetShown(isAssistant)
            window.editDesc:SetEnabled(isAssistant and ownerOnline)
        end
        if window.UpdateReannounceControl then window.UpdateReannounceControl() end
        window.roleSelector:Update()
        local blockedByStatic = e.staticOnly == true and not isAllowedInStaticEvent(e, identity)
        local canJoin=not e.relayed and not pending and not blockedByStatic and (not e.people[identity] or e.statuses[identity]=='rejected')
        local hasReannounce = window.reannounce and window.reannounce:IsShown()
        local canToggleStatic = own and not e.cancelled and not e.relayed and (e.staticOnly == true or e.staticOrigin == true)
        local canSyncStatic = own and not e.cancelled and not e.relayed and e.staticOnly == true
        if window.staticToggle then
            window.staticToggle:SetShown(canToggleStatic)
            if canToggleStatic then
                window.staticToggle:SetText(e.staticOnly == true and T('Відкрити донабір') or T('Закрити для статика'))
            end
        end
        if window.staticSyncBtn then
            window.staticSyncBtn:SetShown(canSyncStatic)
        end
        local canOpenRotation = own and not e.cancelled and not e.relayed
        if window.rotationBtn then
            window.rotationBtn:SetShown(canOpenRotation)
        end
        window.join:SetShown(canJoin)
        window.roleSelector:SetShown(canJoin)
        if window.detailsScroll then
            local extraBottomH = ((canToggleStatic or canOpenRotation or canSyncStatic) and not canJoin) and 34 or 0
            local extraJoinTopH = (canJoin and canSyncStatic and window.embedded) and 32 or 0
            local viewH = window.embedded and (canJoin and ((hasReannounce and 360 or 394) - extraJoinTopH) or (432 - extraBottomH)) or (canJoin and 250 or (284 - extraBottomH))
            window.detailsScroll:SetHeight(viewH)
            if window.detailsScroll.UpdateScrollChildRect then window.detailsScroll:UpdateScrollChildRect() end
            local contentH = window.detailsContent and window.detailsContent:GetHeight() or 250
            local needsScroll = contentH > viewH + 2
            local detailsScrollBar = _G.OldKrakenEventsDetailsScrollScrollBar
            if detailsScrollBar and detailsScrollBar.SetShown then detailsScrollBar:SetShown(needsScroll) end
            if not needsScroll and window.detailsScroll.SetVerticalScroll then
                window.detailsScroll:SetVerticalScroll(0)
            end
        end
        if canJoin then
            if currentRole ~= '' and canPerformRole(identity, currentRole) then window.join:Enable() else window.join:Disable() end
        end
        window.leave:SetShown(not e.relayed and ((pending and pending.role~='leave') or (not pending and e.people[identity] ~= nil and e.statuses[identity]~='rejected')))
        window.cancel:SetShown(e.owner==identity)
        if window.attChips then
            for _, chip in ipairs(window.attChips) do chip:SetShown(canJoin) end
        end
        if window.signupNote then
            local dw = window.detailsWidth or 400
            window.signupNote:SetWidth(math.max(96, dw - 210))
            window.signupNote:SetShown(canJoin)
        end
        if window.leaveBaseX and window.leaveY then
            local dw = window.detailsWidth or 400
            local reJoinY = window.embedded and -484 or (window.leaveY - 39)
            local reJoinH = window.embedded and 28 or 32
            local cancelW = dw >= 380 and 138 or 118
            local stShown = window.staticToggle and window.staticToggle:IsShown()
            local rotShown = window.rotationBtn and window.rotationBtn:IsShown()
            local syncShown = window.staticSyncBtn and window.staticSyncBtn:IsShown()
            local rowY = canJoin and reJoinY or (window.embedded and -524 or (window.leaveY - 39))
            local rowH = canJoin and reJoinH or 28
            local rowRightEdge = canJoin and (window.leaveBaseX + dw - cancelW - 6) or (window.leaveBaseX + dw)
            local availW = math.max(100, rowRightEdge - window.leaveBaseX)
            local stX, stW = nil, nil
            local rotX, rotY, rotW = nil, rowY, nil
            local syncX, syncY, syncW = nil, rowY, nil
            local grid2x2 = canJoin and stShown and rotShown and syncShown and hasReannounce
            if grid2x2 then
                local halfW = math.floor((dw - 6) / 2)
                local topRowY = window.embedded and (reJoinY + 32) or (reJoinY - 32)
                rotX, rotY, rotW = window.leaveBaseX, topRowY, halfW
                syncX, syncY, syncW = window.leaveBaseX + halfW + 6, topRowY, dw - halfW - 6
                stX, stW = window.leaveBaseX, halfW
            elseif stShown and rotShown and syncShown and not canJoin then
                rotW = dw >= 380 and 96 or 84
                syncW = dw >= 380 and 120 or 106
                stW = math.min(170, math.max(136, availW - rotW - syncW - 12))
                stX = rowRightEdge - stW
                syncX = stX - syncW - 6
                rotX = math.max(window.leaveBaseX, syncX - rotW - 6)
            elseif stShown and rotShown then
                rotW = canJoin and math.min(96, math.max(82, math.floor(availW * 0.36))) or 104
                stW = canJoin and math.max(120, availW - rotW - 6) or math.min(170, math.max(138, availW - rotW - 6))
                stX = rowRightEdge - stW
                rotX = math.max(window.leaveBaseX, stX - rotW - 6)
                if syncShown then
                    syncW = math.min(126, availW)
                    syncX = rowRightEdge - syncW
                    syncY = window.embedded and (reJoinY + 32) or (reJoinY - 32)
                end
            elseif stShown then
                stW = math.min(170, math.max(138, availW))
                stX = rowRightEdge - stW
                if syncShown then
                    syncW = math.min(126, availW)
                    if not canJoin and availW >= stW + syncW + 6 then
                        syncX = stX - syncW - 6
                    else
                        syncX = rowRightEdge - syncW
                        syncY = window.embedded and (reJoinY + 32) or (reJoinY - 32)
                    end
                end
            elseif rotShown then
                rotW = math.min(104, availW)
                rotX = rowRightEdge - rotW
                if syncShown then
                    syncW = math.min(126, availW)
                    if not canJoin and availW >= rotW + syncW + 6 then
                        syncX = rotX - syncW - 6
                    else
                        syncX = rowRightEdge - syncW
                        syncY = window.embedded and (reJoinY + 32) or (reJoinY - 32)
                    end
                end
            elseif syncShown then
                syncW = math.min(126, availW)
                syncX = rowRightEdge - syncW
            end
            if stShown and stX and stW then
                window.staticToggle:ClearAllPoints()
                window.staticToggle:SetPoint('TOPLEFT', window, 'TOPLEFT', stX, rowY)
                window.staticToggle:SetSize(stW, rowH)
            end
            if rotShown and rotX and rotW then
                window.rotationBtn:ClearAllPoints()
                window.rotationBtn:SetPoint('TOPLEFT', window, 'TOPLEFT', rotX, rotY)
                window.rotationBtn:SetSize(rotW, rowH)
            end
            if syncShown and syncX and syncW then
                window.staticSyncBtn:ClearAllPoints()
                window.staticSyncBtn:SetPoint('TOPLEFT', window, 'TOPLEFT', syncX, syncY)
                window.staticSyncBtn:SetSize(syncW, rowH)
            end
            window.leave:ClearAllPoints()
            if window.cancel:IsShown() then
                local cancelW = dw >= 380 and 138 or 118
                local joinW = math.min(dw >= 380 and 116 or 106, dw - 140 - cancelW - 6)
                window.join:SetWidth(joinW)
                if canJoin then
                    window.leave:SetPoint('TOPLEFT', window, 'TOPLEFT', window.leaveBaseX + joinW + 6, window.leaveY)
                    window.leave:SetWidth(dw - joinW - cancelW - 12)
                    if window.reannounce then
                        local reW = grid2x2 and (dw - math.floor((dw - 6) / 2) - 6) or cancelW
                        window.reannounce:ClearAllPoints()
                        window.reannounce:SetPoint('TOPLEFT', window, 'TOPLEFT', window.leaveBaseX + dw - reW, reJoinY)
                        window.reannounce:SetSize(reW, reJoinH)
                    end
                    window.cancel:ClearAllPoints()
                    window.cancel:SetPoint('TOPLEFT', window, 'TOPLEFT', window.leaveBaseX + dw - cancelW, window.leaveY)
                    window.cancel:SetWidth(cancelW)
                else
                    if hasReannounce then
                        local bw = math.floor((dw - 12) / 3)
                        window.leave:SetPoint('TOPLEFT', window, 'TOPLEFT', window.leaveBaseX, window.leaveY)
                        window.leave:SetWidth(bw)
                        window.reannounce:ClearAllPoints()
                        window.reannounce:SetPoint('TOPLEFT', window, 'TOPLEFT', window.leaveBaseX + bw + 6, window.leaveY)
                        window.reannounce:SetSize(bw, 34)
                        window.cancel:ClearAllPoints()
                        window.cancel:SetPoint('TOPLEFT', window, 'TOPLEFT', window.leaveBaseX + (bw + 6) * 2, window.leaveY)
                        window.cancel:SetWidth(dw - (bw + 6) * 2)
                    else
                        window.leave:SetPoint('TOPLEFT', window, 'TOPLEFT', window.leaveBaseX, window.leaveY)
                        window.leave:SetWidth(dw - cancelW - 6)
                        window.cancel:ClearAllPoints()
                        window.cancel:SetPoint('TOPLEFT', window, 'TOPLEFT', window.leaveBaseX + dw - cancelW, window.leaveY)
                        window.cancel:SetWidth(cancelW)
                    end
                end
            else
                local joinW = math.max(116, dw - 140)
                window.join:SetWidth(joinW)
                if canJoin then
                    if window.reannounce then
                        window.reannounce:ClearAllPoints()
                        window.reannounce:SetPoint('TOPLEFT', window, 'TOPLEFT', window.leaveBaseX + dw - 138, reJoinY)
                        window.reannounce:SetSize(138, reJoinH)
                    end
                    window.leave:SetPoint('TOPLEFT', window, 'TOPLEFT', window.leaveBaseX + 140, window.leaveY)
                    window.leave:SetWidth(joinW)
                else
                    if hasReannounce then
                        local reW = dw >= 380 and 138 or 124
                        window.leave:SetPoint('TOPLEFT', window, 'TOPLEFT', window.leaveBaseX, window.leaveY)
                        window.leave:SetWidth(dw - reW - 6)
                        window.reannounce:ClearAllPoints()
                        window.reannounce:SetPoint('TOPLEFT', window, 'TOPLEFT', window.leaveBaseX + dw - reW, window.leaveY)
                        window.reannounce:SetSize(reW, 34)
                    else
                        window.leave:SetPoint('TOPLEFT', window, 'TOPLEFT', window.leaveBaseX, window.leaveY)
                        window.leave:SetWidth(dw)
                    end
                end
            end
        end
    else
        if window.detailsDivider then window.detailsDivider:Hide() end
        if window.participantsDivider then window.participantsDivider:Hide() end
        window.roleSummary:Hide(); window.roleFlex:Hide(); window.flexButton:Hide(); for _,button in ipairs(window.roleButtons) do button:Hide() end; for _,column in ipairs(window.roleColumns) do column:Hide() end
        window.participantHeader:Hide(); window.detailsTitle:Hide(); window.details:ClearAllPoints(); window.details:SetPoint('TOPLEFT',window.detailsContent,'TOPLEFT',0,0)
        window.details:SetText(T('Оберіть подію зі списку.')); window.inviteAll:Hide(); if window.duplicate then window.duplicate:Hide() end; if window.edit then window.edit:Hide() end; if window.assistantsBtn then window.assistantsBtn:Hide() end; if window.assistantsPanel then window.assistantsPanel:Hide() end; if window.editDesc then window.editDesc:Hide() end; if window.reannounce then window.reannounce:Hide(); window.reannounce:SetScript('OnUpdate', nil) end; if window.staticToggle then window.staticToggle:Hide() end; if window.staticSyncBtn then window.staticSyncBtn:Hide() end; if window.rotationBtn then window.rotationBtn:Hide() end; window.cancel:Hide(); window.join:Hide(); window.leave:Hide(); window.roleSelector:Hide()
        if window.attChips then for _, chip in ipairs(window.attChips) do chip:Hide() end end
        if window.signupNote then window.signupNote:Hide() end
        if not window.embedded and window.detailsScroll then window.detailsScroll:SetHeight(320) end
        local detailsScrollBar = _G.OldKrakenEventsDetailsScrollScrollBar
        if detailsScrollBar and detailsScrollBar.SetShown then detailsScrollBar:SetShown(false) end
        window.detailsContent:SetHeight(250)
    end
end
local function styleRoleSegment(b, active)
    b.active = active and true or false
    local colors = OldKraken.UIStyle and OldKraken.UIStyle.Colors
    if not colors or type(b.fillParts) ~= 'table' then return end
    local fill = active and colors.primaryButton or colors.button
    local edge = active and colors.primaryButtonEdge or colors.buttonEdge
    if fill then for _, t in ipairs(b.fillParts) do t:SetVertexColor(fill[1], fill[2], fill[3], fill[4] or 1); t.color = fill end end
    if edge then for _, t in ipairs(b.ringParts or {}) do t:SetVertexColor(edge[1], edge[2], edge[3], edge[4] or 1); t.color = edge end end
end
local function roleChoiceLabel(value)
    local icon = (catalog and catalog.roleIcons and catalog.roleIcons[value]) or ''
    return (icon ~= '' and (icon .. ' ') or '') .. '|c' .. (roleColors[value] or 'ffb5b5b5') .. (roles[value] or T('Невідомо')) .. '|r'
end
local function createRoleSelector(parent, x, y, width)
    local selector = CreateFrame('Frame', nil, parent)
    selector:SetSize(width, 34)
    selector:SetPoint('TOPLEFT', parent, 'TOPLEFT', x, y)
    selector.buttons = {}
    selector.allowedRoles = {}
    selector.mode = 'none'
    selector.selectedRole = ''
    for i = 1, 3 do
        local b = CreateFrame('Button', nil, selector, 'UIPanelButtonTemplate')
        OldKraken.UIStyle.Button(b, nil, {rounded = true})
        b:SetSize(42, 34)
        b:SetScript('OnClick', function(self)
            if not self.role or not canPerformRole(identity, self.role) then return end
            currentRole = self.role
            selector:Update()
        end)
        b:SetScript('OnEnter', function(self)
            if GameTooltip and self.role then
                GameTooltip:SetOwner(self, 'ANCHOR_TOP')
                GameTooltip:SetText(roles[self.role] or self.role)
                GameTooltip:Show()
            end
        end)
        b:SetScript('OnLeave', function() if GameTooltip then GameTooltip:Hide() end end)
        b:Hide()
        selector.buttons[i] = b
    end
    local badge = CreateFrame('Frame', nil, selector)
    if OldKraken.UIStyle and OldKraken.UIStyle.Panel then
        OldKraken.UIStyle.Panel(badge, 0, 0, width, 34)
    end
    badge:SetSize(width, 34)
    badge:SetPoint('TOPLEFT', selector, 'TOPLEFT', 0, 0)
    badge.text = badge:CreateFontString(nil, 'OVERLAY', 'GameFontHighlightSmall')
    readableFont(badge.text, 13)
    badge.text:SetPoint('LEFT', badge, 'LEFT', 10, 0)
    badge.text:SetPoint('RIGHT', badge, 'RIGHT', -10, 0)
    badge.text:SetJustifyH('CENTER')
    badge.text:SetWordWrap(false)
    badge:Hide()
    selector.badge = badge
    function selector:Update()
        local allowed = {}
        for _, candidate in ipairs({'tank', 'healer', 'dps'}) do
            if canPerformRole(identity, candidate) then allowed[#allowed + 1] = candidate end
        end
        self.allowedRoles = allowed
        if currentRole == 'flex' or not canPerformRole(identity, currentRole) then
            currentRole = allowed[1] or ''
        end
        self.selectedRole = currentRole
        if #allowed >= 2 then
            self.mode = 'buttons'
            self.badge:Hide()
            local gap = 4
            local btnW = math.floor((width - gap * (#allowed - 1)) / #allowed)
            for i = 1, 3 do
                local b = self.buttons[i]
                local r = allowed[i]
                if r then
                    b.role = r
                    b:SetSize(btnW, 34)
                    b:ClearAllPoints()
                    b:SetPoint('TOPLEFT', self, 'TOPLEFT', (i - 1) * (btnW + gap), 0)
                    b:SetText((catalog and catalog.roleIcons and catalog.roleIcons[r]) or (roles[r] or r))
                    styleRoleSegment(b, r == currentRole)
                    b:Show()
                else
                    b.role = nil
                    b.active = false
                    b:Hide()
                end
            end
        elseif #allowed == 1 then
            self.mode = 'badge'
            for i = 1, 3 do self.buttons[i].role = nil; self.buttons[i].active = false; self.buttons[i]:Hide() end
            self.badge.text:SetText(roleChoiceLabel(allowed[1]))
            self.badge:Show()
        else
            self.mode = 'none'
            for i = 1, 3 do self.buttons[i].role = nil; self.buttons[i].active = false; self.buttons[i]:Hide() end
            self.badge.text:SetText(T('|cff9aa5b1Немає доступної ролі|r'))
            self.badge:Show()
        end
    end
    return selector
end

local suppressOpenSync = false

local function requestSyncOnOpen()
    if active and comm and type(comm.queue) == 'table' and #comm.queue <= 8 then
        local now = GetTime()
        if now - lastUiQuery >= 20 and comm:SendProtocol('CEVQUERY', '') then
            lastUiQuery = now
        end
    end
end

local function createWindow(parent)
    local f
    local embedded=parent~=nil
    local shift=embedded and 30 or 0
    local detailsWidth=embedded and 400 or 350
    EVENTS_PER_PAGE=embedded and 6 or 4
    if parent then
        f=CreateFrame('Frame','OldKrakenEventsFrame',parent)
    else
        f=CreateFrame('Frame','OldKrakenEventsFrame',UIParent,'BasicFrameTemplateWithInset')
    end
    if not parent then table.insert(UISpecialFrames,'OldKrakenEventsFrame') end
    f:SetSize(parent and 900 or 840,parent and 607 or 560); f:SetPoint('CENTER',parent or UIParent,'CENTER'); f:SetMovable(not parent); f:EnableMouse(true)
    if not parent then
        f:RegisterForDrag('LeftButton'); f:SetScript('OnDragStart',f.StartMoving); f:SetScript('OnDragStop',f.StopMovingOrSizing)
    end
    f:SetClampedToScreen(true)
    if not parent then OldKraken.UIStyle.Window(f) end
    f.detailsWidth=detailsWidth
    f.embedded=embedded
    if OldKraken.BindGuildTitle then OldKraken.BindGuildTitle(f, T('Події гільдії')) end

    -- Right-side header controls (shared left title 'Івенти' belongs to UIHub)
    f.alertButton=action(f,T('Сповіщення: увімк.'),732,0,168,function() Events:SetAlertsEnabled(not Events:AlertsEnabled()); refresh() end,nil,{height=26})
    local alertLabel=f.alertButton:GetFontString()
    if alertLabel then
        alertLabel:ClearAllPoints()
        alertLabel:SetPoint('LEFT',f.alertButton,'LEFT',24,0)
        alertLabel:SetPoint('RIGHT',f.alertButton,'RIGHT',-8,0)
        alertLabel:SetWordWrap(false)
        if OldKraken.UIStyle.Font then OldKraken.UIStyle.Font(alertLabel, 12) end
        local mutedText=OldKraken.UIStyle.Colors and OldKraken.UIStyle.Colors.mutedText
        if mutedText then alertLabel:SetTextColor(mutedText[1],mutedText[2],mutedText[3]) end
    end
    f.alertDot=f.alertButton:CreateTexture(nil,'OVERLAY')
    f.alertDot:SetSize(8,8); f.alertDot:SetPoint('LEFT',f.alertButton,'LEFT',10,0)
    local green={0.349,0.902,0.502,1}
    f.alertDot:SetColorTexture(green[1],green[2],green[3],1)

    local note=f:CreateFontString(nil,'OVERLAY','GameFontHighlight')
    note:SetText(T('Час — місцевий'))
    if OldKraken.UIStyle.Font then OldKraken.UIStyle.Font(note, 13) end
    local muted=OldKraken.UIStyle.Colors and OldKraken.UIStyle.Colors.mutedText
    if muted then note:SetTextColor(muted[1],muted[2],muted[3]) end
    note:SetPoint('RIGHT',f.alertButton,'LEFT',-14,0)
    f.timeNote=note

    f.creationMode=false
    if OldKraken.UIStyle.SegmentedTabs then
        f.tabBar=OldKraken.UIStyle.SegmentedTabs(f,{
            {key='events',label=T('Події'),width=84},
            {key='create',label=T('Створити івент'),width=148},
        },function(key)
            if f.ResetDraft then f:ResetDraft() end
            f.creationMode=(key=='create')
            refresh()
        end,{active='events',height=40,edgeKey='buttonEdge',rounded=true})
        f.tabBar:SetPoint('TOPLEFT',f,'TOPLEFT',0,-47)
        f.eventsTab=f.tabBar.tabs.events
        f.createTab=f.tabBar.tabs.create
    else
        f.eventsTab=action(f,T('Події'),0,-47,100,function() if f.ResetDraft then f:ResetDraft() end; f.creationMode=false; refresh() end)
        f.createTab=action(f,T('Створити івент'),108,-47,130,function() if f.ResetDraft then f:ResetDraft() end; f.creationMode=true; refresh() end,'primary')
    end

    f.empty=f:CreateFontString(nil,'OVERLAY','GameFontHighlight'); f.empty:SetPoint('TOP',f,'TOP',0,embedded and -245 or -210); f.empty:SetWidth(520); f.empty:SetJustifyH('CENTER'); f.empty:SetText(T('Найближчих подій немає. Заплануйте першу подію для гільдії.'))
    f.emptyAction=action(f,T('Створити подію'),0,0,150,function() if f.ResetDraft then f:ResetDraft() end; f.creationMode=true; refresh(); if f.title then f.title:SetFocus() end end,'primary'); f.emptyAction:ClearAllPoints(); f.emptyAction:SetPoint('TOP',f.empty,'BOTTOM',0,-14)
    f.eventRows=rows
    for i=1,EVENTS_PER_PAGE do
        local index=i
        rows[i]=action(f,'',0,-103-(i-1)*77,embedded and 450 or 420,function() local entry=f.visible and f.visible[(page-1)*EVENTS_PER_PAGE+index]; if entry then selected=entry.key; refresh() end end)
        rows[i]:SetHeight(70)
        rows[i].art=rows[i]:CreateTexture(nil,'ARTWORK'); rows[i].art:SetPoint('TOPLEFT',rows[i],'TOPLEFT',10,-11); rows[i].art:SetSize(48,48)
        rows[i].title=rows[i]:CreateFontString(nil,'OVERLAY','GameFontNormal'); rows[i].title:SetPoint('TOPLEFT',rows[i],'TOPLEFT',68,-10); rows[i].title:SetWidth(embedded and 264 or 234); rows[i].title:SetJustifyH('LEFT'); rows[i].title:SetWordWrap(false); rows[i].title:SetHeight(22); readableFont(rows[i].title,15)
        local goldColor = OldKraken.UIStyle.Colors and OldKraken.UIStyle.Colors.brandGold
        if goldColor then rows[i].title:SetTextColor(goldColor[1], goldColor[2], goldColor[3]) end
        rows[i].meta=rows[i]:CreateFontString(nil,'OVERLAY','GameFontHighlight'); rows[i].meta:SetPoint('TOPLEFT',rows[i],'TOPLEFT',68,-38); rows[i].meta:SetWidth(embedded and 230 or 200); rows[i].meta:SetJustifyH('LEFT'); rows[i].meta:SetWordWrap(false); rows[i].meta:SetHeight(20); readableFont(rows[i].meta,13)
        local mutedColor = OldKraken.UIStyle.Colors and OldKraken.UIStyle.Colors.mutedText
        if mutedColor then rows[i].meta:SetTextColor(mutedColor[1], mutedColor[2], mutedColor[3]) end
        rows[i].date=rows[i]:CreateFontString(nil,'OVERLAY','GameFontHighlightSmall'); rows[i].date:SetPoint('TOPRIGHT',rows[i],'TOPRIGHT',-12,-12); rows[i].date:SetWidth(106); rows[i].date:SetJustifyH('RIGHT'); rows[i].date:SetWordWrap(false); readableFont(rows[i].date,12)
        if mutedColor then rows[i].date:SetTextColor(mutedColor[1], mutedColor[2], mutedColor[3]) end
        rows[i].myBadge=rows[i]:CreateFontString(nil,'OVERLAY','GameFontHighlightSmall'); rows[i].myBadge:SetPoint('BOTTOMRIGHT',rows[i],'BOTTOMRIGHT',-38,10); rows[i].myBadge:SetWidth(90); rows[i].myBadge:SetJustifyH('RIGHT'); rows[i].myBadge:SetWordWrap(false); readableFont(rows[i].myBadge,11); rows[i].myBadge:Hide()
        local remove=CreateFrame('Button',nil,rows[i]); rows[i].delete=remove
        OldKraken.UIStyle.Button(remove)
        remove:SetSize(26,26); remove:SetPoint('BOTTOMRIGHT',rows[i],'BOTTOMRIGHT',-8,7)
        remove:SetHitRectInsets(-2,-2,-2,-2)
        remove.glyph=remove:CreateTexture(nil,'ARTWORK')
        remove.glyph:SetTexture('Interface\\AddOns\\' .. OldKraken.name .. '\\Media\\IconTrash.tga')
        remove.glyph:SetSize(16,16)
        remove.glyph:SetPoint('CENTER',remove,'CENTER',0,0)
        remove.glyph:SetVertexColor(0.9,0.32,0.3,1)
        remove:SetScript('OnClick',function()
            local entry=f.visible and f.visible[(page-1)*EVENTS_PER_PAGE+index]; local e=entry and events[entry.key]
            if not active or not e or e.owner~=identity or e.cancelled then return end
            local key,expectedProfile,expectedIdentity=entry.key,profile,identity
            local popup=StaticPopup_Show('OLDKRAKEN_EVENT_DELETE',displayEventTitle(e),nil,function()
                if not active or profile~=expectedProfile or identity~=expectedIdentity or not Events:Cancel(key) then chatError(T('Old Kraken: не вдалося видалити подію.')); return end
                if selected==key then selected=nil; refresh() end
            end)
            if not popup then chatError(T('Old Kraken: не вдалося відкрити підтвердження видалення.')); return end
            if not popup.oldKrakenRestoreHook then
                popup:HookScript('OnHide',function(self) if self.oldKrakenStrata then self:SetFrameStrata(self.oldKrakenStrata); self.oldKrakenStrata=nil end end)
                popup.oldKrakenRestoreHook=true
            end
            if not popup.oldKrakenStrata then popup.oldKrakenStrata=popup:GetFrameStrata() end
            popup:SetFrameStrata('FULLSCREEN_DIALOG')
        end)
        rows[i]:SetScript('OnEnter',function() if remove:IsShown() and remove.SetAlpha then remove:SetAlpha(1) end end)
        rows[i]:SetScript('OnLeave',function() if remove.SetAlpha then remove:SetAlpha(0) end end)
        remove:SetScript('OnEnter',function(self)
            if remove.SetAlpha then remove:SetAlpha(1) end
            if GameTooltip then GameTooltip:SetOwner(self,'ANCHOR_RIGHT'); GameTooltip:SetText(T('Видалити подію')); GameTooltip:Show() end
        end)
        remove:SetScript('OnLeave',function()
            if remove.SetAlpha then remove:SetAlpha(0) end
            if GameTooltip then GameTooltip:Hide() end
        end)
        remove:Hide()
    end
    f.previousPage=action(f,'‹',138+(embedded and 5 or 0),embedded and -568 or -380,45,function() page=page-1; refresh() end,nil,{rounded=true,height=24})
    f.pageLabel=f:CreateFontString(nil,'OVERLAY','GameFontHighlightSmall')
    f.pageLabel:SetPoint('TOPLEFT',f,'TOPLEFT',191+(embedded and 5 or 0),embedded and -573 or -385); f.pageLabel:SetWidth(64); f.pageLabel:SetJustifyH('CENTER')
    f.nextPage=action(f,'›',263+(embedded and 5 or 0),embedded and -568 or -380,45,function() page=page+1; refresh() end,nil,{rounded=true,height=24})

    if OldKraken.UIStyle.PanelFrame then
        f.detailPanel = OldKraken.UIStyle.PanelFrame(f, 'buttonEdge')
    else
        f.detailPanel = CreateFrame('Frame', nil, f)
        OldKraken.UIStyle.Panel(f.detailPanel, 0, 0, detailsWidth + 24, embedded and 504 or 428)
    end
    f.detailPanel:SetPoint('TOPLEFT', f, 'TOPLEFT', 450 + shift - 12, -103)
    f.detailPanel:SetSize(detailsWidth + 24, embedded and 504 or 428)

    local scroll=CreateFrame('ScrollFrame','OldKrakenEventsDetailsScroll',f,'UIPanelScrollFrameTemplate'); scroll:SetPoint('TOPLEFT',f,'TOPLEFT',450+shift,embedded and -117 or -103); scroll:SetSize(detailsWidth-16,embedded and 432 or 320)
    f.detailsScroll = scroll
    if OldKraken.UIStyle.ScrollBar then OldKraken.UIStyle.ScrollBar(scroll, {autoHide = false}) end
    f.detailsContent=CreateFrame('Frame',nil,scroll); f.detailsContent:SetSize(detailsWidth,250); scroll:SetScrollChild(f.detailsContent); f.signupRows={}
    f.detailsTitle=f.detailsContent:CreateFontString(nil,'OVERLAY','GameFontNormalLarge'); f.detailsTitle:SetPoint('TOPLEFT'); f.detailsTitle:SetWidth(detailsWidth - 106); f.detailsTitle:SetJustifyH('LEFT'); f.detailsTitle:SetWordWrap(true); f.detailsTitle:SetTextColor(0.88, 0.69, 0.32, 1); readableFont(f.detailsTitle,16)
    f.duplicate=action(f.detailsContent,T('Дублювати'),detailsWidth-100,0,84,function() if selected and f.OpenDuplicate then f:OpenDuplicate(selected) end end,'primary',{rounded=true,height=24})
    f.duplicate:SetScript('OnEnter',function(self)
        if GameTooltip then GameTooltip:SetOwner(self,'ANCHOR_TOP'); GameTooltip:SetText(T('Дублювати подію')); GameTooltip:AddLine(T('Створити нову подію на основі цієї'),1,1,1,true); GameTooltip:Show() end
    end)
    f.duplicate:SetScript('OnLeave',function() if GameTooltip then GameTooltip:Hide() end end)
    f.duplicate:Hide()

    local function makeDivider(parent)
        if OldKraken.UIStyle.Divider then return OldKraken.UIStyle.Divider(parent) end
        local line = parent:CreateTexture(nil, 'ARTWORK')
        line:SetHeight(1)
        local colors = OldKraken.UIStyle.Colors
        local divColor = colors and colors.divider or {0.18, 0.24, 0.36, 1}
        line:SetColorTexture(divColor[1], divColor[2], divColor[3], divColor[4] or 1)
        return line
    end
    f.detailsDivider = makeDivider(f.detailsContent)
    f.participantsDivider = makeDivider(f.detailsContent)

    f.roleSummary=f.detailsContent:CreateFontString(nil,'OVERLAY','GameFontHighlight'); f.roleSummary:SetWidth(detailsWidth); f.roleSummary:SetJustifyH('LEFT'); f.roleSummary:SetTextColor(0.88, 0.69, 0.32, 1); readableFont(f.roleSummary,15)
    f.roleColumns={}; f.roleButtons={}
    local roleCoords = {tank={0,0.25}, healer={0.25,0.5}, dps={0.5,0.75}, flex={0.75,1}}
    local function roleButton(column,role)
        local button=CreateFrame('Button',nil,f.detailsContent)
        button:SetPoint('TOPLEFT',column,'TOPLEFT',-22,4)
        button.roleIcon = button:CreateTexture(nil, 'ARTWORK')
        button.roleIcon:SetSize(14, 14)
        button.roleIcon:SetPoint('LEFT', column, 'LEFT', -18, 0)
        button.roleIcon:SetTexture('Interface\\AddOns\\' .. OldKraken.name .. '\\Media\\RoleIcons.tga')
        local tc = roleCoords[role] or roleCoords.flex
        if button.roleIcon.SetTexCoord then button.roleIcon:SetTexCoord(tc[1], tc[2], 0, 1) end
        local hl = button:CreateTexture(nil, 'HIGHLIGHT')
        hl:SetAllPoints()
        if hl.SetColorTexture then hl:SetColorTexture(0.28, 0.42, 0.78, 0.14) end
        button:SetHighlightTexture(hl)
        button.activeBg = button:CreateTexture(nil, 'BACKGROUND')
        button.activeBg:SetAllPoints()
        if button.activeBg.SetColorTexture then button.activeBg:SetColorTexture(0.20, 0.31, 0.56, 0.24) end
        button.activeBg:Hide()
        button.activeLine = button:CreateTexture(nil, 'ARTWORK')
        button.activeLine:SetPoint('BOTTOMLEFT', button, 'BOTTOMLEFT', 0, 0)
        button.activeLine:SetPoint('BOTTOMRIGHT', button, 'BOTTOMRIGHT', 0, 0)
        button.activeLine:SetHeight(2)
        if button.activeLine.SetColorTexture then button.activeLine:SetColorTexture(0.478, 0.541, 0.980, 1) end
        button.activeLine:Hide()
        button:SetScript('OnClick',function()
            f.roleFilter=f.roleFilter~=role and role or false
            scroll:SetVerticalScroll(0); refresh()
        end)
        button:SetScript('OnEnter',function(self)
            if GameTooltip then
                GameTooltip:SetOwner(self,'ANCHOR_RIGHT')
                GameTooltip:SetText(T('Фільтр: ')..roles[role])
                GameTooltip:AddLine(T('Повторний клік — показати всіх'),1,1,1,true)
                GameTooltip:AddLine(T('Також фільтрує масовий інвайт у рейд'),0.62,0.71,1,true)
                GameTooltip:Show()
            end
        end)
        button:SetScript('OnLeave',function() if GameTooltip then GameTooltip:Hide() end end)
        return button
    end
    for i=1,3 do
        local column=f.detailsContent:CreateFontString(nil,'OVERLAY','GameFontHighlight')
        column:SetWidth(math.floor(detailsWidth/3)-22); column:SetJustifyH('LEFT'); column:SetWordWrap(true); column:SetSpacing(6); readableFont(column,13)
        f.roleColumns[i]=column
        f.roleButtons[i]=roleButton(column,({'tank','healer','dps'})[i])
    end
    f.roleFlex=f.detailsContent:CreateFontString(nil,'OVERLAY','GameFontHighlight'); f.roleFlex:SetWidth(detailsWidth-22); f.roleFlex:SetJustifyH('LEFT'); readableFont(f.roleFlex,13)
    f.flexButton=roleButton(f.roleFlex,'flex'); f.flexButton:SetWidth(detailsWidth)
    f.participantHeader=f.detailsContent:CreateFontString(nil,'OVERLAY','GameFontNormal'); f.participantHeader:SetWidth(detailsWidth); f.participantHeader:SetJustifyH('LEFT'); f.participantHeader:SetTextColor(0.88, 0.69, 0.32, 1); readableFont(f.participantHeader,15)
    f.details=f.detailsContent:CreateFontString(nil,'OVERLAY','GameFontHighlight'); f.details:SetPoint('TOPLEFT',f.detailsContent,'TOPLEFT',0,0); f.details:SetWidth(detailsWidth-18); f.details:SetJustifyH('LEFT'); f.details:SetJustifyV('TOP'); f.details:SetWordWrap(true); f.details:SetSpacing(4); readableFont(f.details,15)
    local currentAttendance = nil
    local attY = embedded and -524 or -360
    f.attChips = {}
    local attDefs = {
        {key = nil, label = T('Йду'), x = 450 + shift, w = 52},
        {key = 'maybe', label = T('Можливо'), x = 450 + shift + 56, w = 72},
        {key = 'late', label = T('Спізнюсь'), x = 450 + shift + 132, w = 74},
    }
    for _, ad in ipairs(attDefs) do
        local chip
        if OldKraken.UIStyle.Chip then
            chip = OldKraken.UIStyle.Chip(f, ad.label, {width = ad.w, height = 26, fontSize = 11, rounded = true, center = true, selStyle = true, active = ad.key == nil})
            chip:SetPoint('TOPLEFT', f, 'TOPLEFT', ad.x, attY)
        else
            chip = action(f, ad.label, ad.x, attY, ad.w, function() end, nil, {rounded = true, height = 26})
            function chip:SetActive(a) self.active = a and true or false end
        end
        chip.attKey = ad.key
        chip:SetScript('OnClick', function()
            currentAttendance = ad.key
            for _, c in ipairs(f.attChips) do if c.SetActive then c:SetActive(c.attKey == currentAttendance) end end
        end)
        chip:Hide()
        f.attChips[#f.attChips + 1] = chip
    end
    f.signupNote = CreateFrame('EditBox', nil, f, 'InputBoxTemplate')
    OldKraken.UIStyle.Input(f.signupNote, {rounded = true})
    f.signupNote:SetPoint('TOPLEFT', f, 'TOPLEFT', 450 + shift + 210, attY)
    f.signupNote:SetSize(detailsWidth - 210, 26)
    f.signupNote:SetAutoFocus(false); f.signupNote:SetTextInsets(8, 8, 0, 0); f.signupNote:SetText('')
    if f.signupNote.SetMaxBytes then f.signupNote:SetMaxBytes(40) end
    f.signupNote:SetScript('OnEscapePressed', function(self) self:ClearFocus() end)
    local signupNoteHint = f.signupNote:CreateFontString(nil, 'OVERLAY', 'GameFontDisableSmall')
    signupNoteHint:SetPoint('LEFT', f.signupNote, 'LEFT', 8, 0)
    signupNoteHint:SetText(T('Примітка...'))
    f.signupNote:SetScript('OnEditFocusGained', function() signupNoteHint:Hide() end)
    f.signupNote:SetScript('OnEditFocusLost', function(self) signupNoteHint:SetShown((self:GetText() or '') == '') end)
    f.signupNote:SetScript('OnTextChanged', function(self)
        local hasText = (self:GetText() or '') ~= ''
        if self.HasFocus and self:HasFocus() then signupNoteHint:Hide() else signupNoteHint:SetShown(not hasText) end
    end)
    f.signupNote:Hide()
    local function resetSignupDraft()
        currentAttendance = nil
        for _, c in ipairs(f.attChips) do if c.SetActive then c:SetActive(c.attKey == nil) end end
        if f.signupNote then f.signupNote:SetText(''); f.signupNote:ClearFocus() end
    end
    f.ResetSignupDraft = resetSignupDraft
    f.roleSelector=createRoleSelector(f,450+shift,embedded and -562 or -395,134)
    f.join=action(f,T('Записатися'),450+shift+140,embedded and -562 or -395,116,function()
        if selected and currentRole~='' then
            local noteText = f.signupNote and f.signupNote:GetText() or ''
            if Events:Signup(selected, currentRole, currentAttendance, noteText) then
                resetSignupDraft()
            else
                chatError(T('Old Kraken: не вдалося записатися; перевірте місця та зв’язок.'))
            end
        end
    end,'primary',{rounded=true,height=34})
    f.leaveBaseX = 450 + shift
    f.leaveY = embedded and -562 or -395
    f.leave=action(f,T('Виписатися'),f.leaveBaseX+140,f.leaveY,116,function() if selected then Events:Signup(selected,'leave') end end,nil,{rounded=true,height=34})
    f.cancel=action(f,T('Скасувати подію'),450+shift+262,embedded and -562 or -395,138,function() if selected then Events:Cancel(selected) end end,'danger',{rounded=true,height=34})
    local reannounceElapsed = 0
    local function onReannounceUpdate(self, elapsed)
        reannounceElapsed = reannounceElapsed + (elapsed or 0)
        if reannounceElapsed < 0.5 then return end
        reannounceElapsed = 0
        if f.UpdateReannounceControl then f.UpdateReannounceControl() end
    end
    f.reannounce=action(f,T('Реанонс'),450+shift+detailsWidth-138,embedded and -524 or -434,138,function()
        if not selected then return end
        local ok, reason, seconds = Events:Reannounce(selected)
        if ok then
            chatInfo(T('Old Kraken: анонс події надіслано в чат гільдії.'))
        elseif reason == 'cooldown' then
            chatError(string.format(T('Old Kraken: зачекайте %02d:%02d перед повторним анонсом.'), math.floor((seconds or 0) / 60), (seconds or 0) % 60))
        else
            chatError(T('Old Kraken: не вдалося надіслати реанонс; перевірте права, час події та чи автор онлайн.'))
        end
        if f.UpdateReannounceControl then f.UpdateReannounceControl() end
    end,nil,{rounded=true,height=32})
    f.reannounce:SetScript('OnEnter',function(self)
        if GameTooltip then
            GameTooltip:SetOwner(self,'ANCHOR_TOP')
            GameTooltip:SetText(T('Реанонс'))
            GameTooltip:AddLine(T('Повторно опублікувати анонс події в чат гільдії. Інтервал — 5 хвилин.'),1,1,1,true)
            GameTooltip:Show()
        end
    end)
    f.reannounce:SetScript('OnLeave',function() if GameTooltip then GameTooltip:Hide() end end)
    f.reannounce:Hide()
    f.staticToggle=action(f,T('Відкрити донабір'),450+shift+detailsWidth-170,embedded and -524 or -434,170,function()
        if not selected then return end
        local e = events[selected]
        if not e then return end
        local nextStaticOnly = not (e.staticOnly == true)
        if Events:SetStaticOnly(selected, nextStaticOnly) then
            if nextStaticOnly then
                chatInfo(T('Old Kraken: подію закрито для учасників статика.'))
            else
                chatInfo(T('Old Kraken: подію відкрито для донабору в гільдії.'))
            end
        end
    end,nil,{rounded=true,height=28})
    f.staticToggle:Hide()
    local function reportStaticSyncResult(ok, addedOrErr, staticName)
        if ok then
            local added = tonumber(addedOrErr) or 0
            if added > 0 then
                chatInfo(string.format(T('Old Kraken: додано %d учасн. зі статика «%s».'), added, staticName or ''))
            else
                chatInfo(T('Old Kraken: нових учасників у статику не знайдено.'))
            end
        elseif addedOrErr == 'no_static' or addedOrErr == 'no_statics' then
            chatError(T('Old Kraken: не знайдено ваш статик для синхронізації ростера.'))
        else
            chatError(T('Old Kraken: не вдалося підтягнути учасників зі статика.'))
        end
    end
    local staticSyncMenu = CreateFrame('Frame', 'OldKrakenEventsStaticSyncMenu', f, 'UIDropDownMenuTemplate')
    f.staticSyncBtn = action(f, T('+ Із статика'), 450 + shift + detailsWidth - 296, embedded and -524 or -434, 120, function(self)
        if not selected then return end
        local e = events[selected]
        if not e then return end
        local candidates = Events:GetStaticSyncCandidates(selected)
        if #candidates == 0 then
            reportStaticSyncResult(false, 'no_static')
            return
        end
        if #candidates == 1 or (type(e.sourceStaticId) == 'string' and e.sourceStaticId ~= '' and candidates[1].id == e.sourceStaticId) then
            local ok, addedOrErr, staticName = Events:AddMissingFromStatic(selected, candidates[1].id)
            reportStaticSyncResult(ok, addedOrErr, staticName)
            return
        end
        local eventKeyForMenu = selected
        if type(UIDropDownMenu_Initialize) == 'function' and type(ToggleDropDownMenu) == 'function' then
            UIDropDownMenu_Initialize(staticSyncMenu, function(_, level)
                for i = 1, #candidates do
                    local cand = candidates[i]
                    local item = UIDropDownMenu_CreateInfo()
                    item.text = cand.name or cand.id
                    item.notCheckable = true
                    item.func = function()
                        local ok, addedOrErr, staticName = Events:AddMissingFromStatic(eventKeyForMenu, cand.id)
                        reportStaticSyncResult(ok, addedOrErr, staticName)
                    end
                    UIDropDownMenu_AddButton(item, level)
                end
            end, 'MENU')
            ToggleDropDownMenu(1, nil, staticSyncMenu, self, 0, 0)
        else
            local ok, addedOrErr, staticName = Events:AddMissingFromStatic(eventKeyForMenu, candidates[1].id)
            reportStaticSyncResult(ok, addedOrErr, staticName)
        end
    end, nil, { rounded = true, height = 28 })
    f.staticSyncBtn:SetScript('OnEnter', function(self)
        if GameTooltip then
            GameTooltip:SetOwner(self, 'ANCHOR_TOP')
            GameTooltip:SetText(T('Підтягнути зі статика'))
            GameTooltip:AddLine(T('Додає відсутніх учасників із ростера вашого статика (основа → прийняті, резерв → резерв). Наявні записи та відмови не змінюються.'), 1, 1, 1, true)
            GameTooltip:Show()
            if OldKraken.UIStyle and type(OldKraken.UIStyle.ApplyTooltipFont) == 'function' then OldKraken.UIStyle.ApplyTooltipFont(GameTooltip) end
        end
    end)
    f.staticSyncBtn:SetScript('OnLeave', function() if GameTooltip then GameTooltip:Hide() end end)
    f.staticSyncBtn:Hide()
    f.rotationBaseX = 450 + shift + detailsWidth - 110
    f.rotationY = embedded and -524 or -434
    f.rotationBtn = action(f, T('Ротація'), f.rotationBaseX, f.rotationY, 110, function()
        if selected then Events:OpenRotation(selected) end
    end, nil, { rounded = true, height = 28 })
    f.rotationBtn:Hide()
    function f.UpdateReannounceControl()
        local e = selected and events[selected]
        local canShow = active and not f.creationMode and type(e) == 'table' and not e.cancelled and not e.relayed
            and (e.owner == identity or (type(e.assistants) == 'table' and e.assistants[identity] == true))
        f.reannounce:SetShown(canShow)
        if not canShow then
            reannounceElapsed = 0
            f.reannounce:SetScript('OnUpdate', nil)
            return
        end
        local rem = Events:GetReannounceRemaining(selected)
        if rem > 0 then
            f.reannounce:SetText(string.format(T('Анонс %02d:%02d'), math.floor(rem / 60), rem % 60))
            f.reannounce:SetEnabled(false)
            reannounceElapsed = 0
            f.reannounce:SetScript('OnUpdate', onReannounceUpdate)
        else
            f.reannounce:SetText(T('Реанонс'))
            local inGuild = type(IsInGuild) == 'function' and IsInGuild()
            f.reannounce:SetEnabled(inGuild and canReannounce(e, identity))
            reannounceElapsed = 0
            f.reannounce:SetScript('OnUpdate', nil)
        end
    end
    f.inviteAll=action(f,T('Запросити всіх у рейд'),450+shift+detailsWidth-180,-47,180,function() if selected then Events:InviteAll(selected) end end,'primary',{rounded=true,height=32})
    f.inviteAll:Hide()
    f.editBaseX = 450 + shift + detailsWidth - 110
    f.editY = -47
    f.edit=action(f,T('Редагувати'),f.editBaseX,f.editY,110,function() if selected and f.OpenEdit then f:OpenEdit(selected) end end,nil,{rounded=true,height=32})
    f.edit:Hide()
    f.editDesc=action(f,T('Редагувати опис'),450+shift+detailsWidth-140,-47,140,function() if selected and f.OpenEditDescription then f:OpenEditDescription(selected) end end,nil,{rounded=true,height=32})
    f.editDesc:SetScript('OnEnter',function(self)
        if GameTooltip and self.IsEnabled and not self:IsEnabled() then
            GameTooltip:SetOwner(self,'ANCHOR_TOP'); GameTooltip:SetText(T('Доступно, коли автор події онлайн.')); GameTooltip:Show()
        end
    end)
    f.editDesc:SetScript('OnLeave',function() if GameTooltip then GameTooltip:Hide() end end)
    f.editDesc:Hide()
    f.assistantsBtn=action(f,T('Асистенти'),f.editBaseX-108,f.editY,100,function()
        if f.assistantsPanel:IsShown() then f.assistantsPanel:Hide() else if f.RefreshAssistantsPanel then f:RefreshAssistantsPanel() end; f.assistantsPanel:Show() end
    end,nil,{rounded=true,height=32})
    f.assistantsBtn:Hide()

    local astPanel = CreateFrame('Frame', nil, f, 'BackdropTemplate')
    astPanel:SetSize(296, 356)
    astPanel:SetPoint('TOPRIGHT', f.assistantsBtn, 'BOTTOMRIGHT', 0, -6)
    astPanel:SetFrameLevel(f:GetFrameLevel() + 25)
    astPanel:EnableMouse(true)
    if astPanel.SetBackdrop then
        astPanel:SetBackdrop({bgFile='Interface\\Buttons\\WHITE8X8', edgeFile='Interface\\Buttons\\WHITE8X8', edgeSize=1})
        astPanel:SetBackdropColor(0.055, 0.07, 0.095, 0.98)
        astPanel:SetBackdropBorderColor(0.35, 0.42, 0.54, 1)
    end
    local astBackdrop = CreateFrame('Button', nil, f)
    astBackdrop:SetAllPoints(parent or f)
    astBackdrop:SetFrameLevel(math.max(1, astPanel:GetFrameLevel() - 1))
    astBackdrop:EnableMouse(true)
    astBackdrop:Hide()
    astBackdrop:SetScript('OnClick', function() astPanel:Hide() end)
    astPanel:SetScript('OnShow', function() astBackdrop:Show() end)
    astPanel:SetScript('OnHide', function() astBackdrop:Hide() end)
    astPanel.title = astPanel:CreateFontString(nil, 'OVERLAY', 'GameFontNormal')
    astPanel.title:SetPoint('TOPLEFT', astPanel, 'TOPLEFT', 12, -10)
    astPanel.title:SetText(T('Асистенти події'))
    local astSelected, astCandidates, astOffset = nil, {}, 0
    local CANDIDATE_ROWS = 5
    local astSearch = CreateFrame('EditBox', nil, astPanel, 'InputBoxTemplate')
    OldKraken.UIStyle.Input(astSearch, {rounded = true})
    astSearch:SetSize(186, 26)
    astSearch:SetPoint('TOPLEFT', astPanel, 'TOPLEFT', 12, -34)
    astSearch:SetAutoFocus(false)
    astSearch:SetText('')
    local astSearchHint = astSearch:CreateFontString(nil, 'OVERLAY', 'GameFontDisableSmall')
    astSearchHint:SetPoint('LEFT', astSearch, 'LEFT', 8, 0)
    astSearchHint:SetText(T('Пошук гравця...'))
    astSearch:SetScript('OnEditFocusGained', function() astSearchHint:Hide() end)
    astSearch:SetScript('OnEditFocusLost', function(self) astSearchHint:SetShown((self:GetText() or '') == '') end)
    local astAddBtn
    local function addSelectedAssistant(target)
        local candidate = target or astSelected
        if not candidate then
            local q = (astSearch:GetText() or ''):match('^%s*(.-)%s*$'):lower()
            if q ~= '' then
                for _, name in ipairs(astCandidates) do
                    if name:lower() == q then candidate = name; break end
                end
            end
        end
        if selected and candidate then
            if Events:AddAssistant(selected, candidate) then
                astSelected = nil
                astOffset = 0
                astSearch:SetText('')
                if astSearchHint then
                    local focused = type(astSearch.HasFocus) == 'function' and astSearch:HasFocus()
                    astSearchHint:SetShown(not focused)
                end
                if f.RefreshAssistantsPanel then f:RefreshAssistantsPanel() end
            else
                chatError(T('Old Kraken: не вдалося додати асистента.'))
            end
        end
    end
    astAddBtn = action(astPanel, T('Додати'), 204, -34, 80, function()
        addSelectedAssistant()
    end, 'primary', {rounded = true, height = 26})
    local astCandidateList = CreateFrame('Frame', nil, astPanel)
    astCandidateList:SetSize(272, CANDIDATE_ROWS * 18)
    astCandidateList:SetPoint('TOPLEFT', astPanel, 'TOPLEFT', 12, -64)
    astCandidateList:EnableMouseWheel(true)
    local astScrollTrack = astCandidateList:CreateTexture(nil, 'BACKGROUND')
    astScrollTrack:SetPoint('TOPRIGHT', astCandidateList, 'TOPRIGHT', 0, 0)
    astScrollTrack:SetPoint('BOTTOMRIGHT', astCandidateList, 'BOTTOMRIGHT', 0, 0)
    astScrollTrack:SetWidth(4)
    astScrollTrack:SetColorTexture(0.15, 0.19, 0.27, 0.65)
    local astScrollThumb = astCandidateList:CreateTexture(nil, 'ARTWORK')
    astScrollThumb:SetWidth(4)
    astScrollThumb:SetColorTexture(0.478, 0.541, 0.980, 0.85)
    astScrollThumb:Hide()
    local astScrollInfo = astPanel:CreateFontString(nil, 'OVERLAY', 'GameFontDisableSmall')
    astScrollInfo:SetPoint('TOPRIGHT', astPanel, 'TOPRIGHT', -12, -160)
    astScrollInfo:SetJustifyH('RIGHT')
    local astCandidateRows = {}
    local function updateRowVisual(row)
        if not row or not row.bg then return end
        if astSelected and row.memberName == astSelected then
            row.bg:SetColorTexture(0.20, 0.31, 0.56, 0.65)
            row.bg:Show()
        elseif row.hovered then
            row.bg:SetColorTexture(0.16, 0.22, 0.34, 0.50)
            row.bg:Show()
        else
            row.bg:Hide()
        end
    end
    local function refreshCandidateRows()
        local total = #astCandidates
        local maxOffset = math.max(0, total - CANDIDATE_ROWS)
        if astOffset > maxOffset then astOffset = maxOffset end
        if astOffset < 0 then astOffset = 0 end
        if total > CANDIDATE_ROWS then
            local trackH = CANDIDATE_ROWS * 18
            local thumbH = math.max(16, math.floor(trackH * CANDIDATE_ROWS / total))
            local travel = math.max(0, trackH - thumbH)
            local topOffset = maxOffset > 0 and math.floor(travel * astOffset / maxOffset) or 0
            astScrollTrack:Show()
            astScrollThumb:ClearAllPoints()
            astScrollThumb:SetPoint('TOPRIGHT', astCandidateList, 'TOPRIGHT', 0, -topOffset)
            astScrollThumb:SetHeight(thumbH)
            astScrollThumb:Show()
            astScrollInfo:SetText(string.format('%d–%d / %d', astOffset + 1, math.min(total, astOffset + CANDIDATE_ROWS), total))
            astScrollInfo:Show()
        else
            astScrollTrack:Hide()
            astScrollThumb:Hide()
            astScrollInfo:Hide()
        end
        local current = selected and events[selected]
        local people = (current and type(current.people) == 'table') and current.people or {}
        local stMap = (current and type(current.statuses) == 'table') and current.statuses or {}
        for i = 1, CANDIDATE_ROWS do
            local row = astCandidateRows[i]
            local name = astCandidates[astOffset + i]
            if name then
                row.memberName = name
                local online = rosterOnline[name] == true
                local prefix = online and '|cff69dc8c• |r' or '|cff7d8796• |r'
                local applied = (people[name] ~= nil and stMap[name] ~= 'rejected') and ('|cff8fa0b5' .. T(' (учасник)') .. '|r') or ''
                row.text:SetText(prefix .. participantName(name, rosterMembers) .. applied)
                updateRowVisual(row)
                row:Show()
            else
                row.memberName = nil
                row.hovered = false
                row:Hide()
            end
        end
    end
    for i = 1, CANDIDATE_ROWS do
        local row = CreateFrame('Button', nil, astCandidateList)
        row:SetSize(264, 18)
        row:SetPoint('TOPLEFT', astCandidateList, 'TOPLEFT', 0, -(i - 1) * 18)
        row.bg = row:CreateTexture(nil, 'BACKGROUND')
        row.bg:SetAllPoints()
        row.bg:SetColorTexture(0.20, 0.31, 0.56, 0.45)
        row.bg:Hide()
        row.text = row:CreateFontString(nil, 'OVERLAY', 'GameFontHighlightSmall')
        row.text:SetPoint('LEFT', row, 'LEFT', 4, 0)
        row.text:SetWidth(256); row.text:SetJustifyH('LEFT'); row.text:SetWordWrap(false)
        row:SetScript('OnEnter', function(self)
            self.hovered = true
            updateRowVisual(self)
        end)
        row:SetScript('OnLeave', function(self)
            self.hovered = false
            updateRowVisual(self)
        end)
        row:SetScript('OnClick', function(self)
            if self.memberName then
                astSelected = self.memberName
                astSearch:SetText(self.memberName)
                if astSearchHint then astSearchHint:SetShown(false) end
                refreshCandidateRows()
            end
        end)
        row:Hide()
        astCandidateRows[i] = row
    end
    astCandidateList:SetScript('OnMouseWheel', function(_, delta)
        astOffset = astOffset - (delta > 0 and 1 or -1)
        refreshCandidateRows()
    end)
    local function rebuildCandidateList()
        ensureRosterCache()
        local current = selected and events[selected]
        local existing = (current and type(current.assistants) == 'table') and current.assistants or {}
        local q = (astSearch:GetText() or ''):match('^%s*(.-)%s*$'):lower()
        astCandidates = {}
        if rosterLoaded then
            for memberName in pairs(rosterMembers) do
                if memberName ~= identity and not existing[memberName] then
                    if q == '' or memberName:lower():find(q, 1, true) then
                        astCandidates[#astCandidates + 1] = memberName
                    end
                end
            end
        end
        local people = (current and type(current.people) == 'table') and current.people or {}
        local stMap = (current and type(current.statuses) == 'table') and current.statuses or {}
        table.sort(astCandidates, function(a, b)
            local aa = people[a] ~= nil and stMap[a] ~= 'rejected'
            local ba = people[b] ~= nil and stMap[b] ~= 'rejected'
            if aa ~= ba then return aa end
            local ao, bo = rosterOnline[a] == true, rosterOnline[b] == true
            if ao ~= bo then return ao end
            return a:lower() < b:lower()
        end)
        refreshCandidateRows()
    end
    astSearch:SetScript('OnTextChanged', function(self)
        local txt = self:GetText() or ''
        if astSearchHint then
            local focused = type(self.HasFocus) == 'function' and self:HasFocus()
            astSearchHint:SetShown(not focused and txt == '')
        end
        if astSelected and txt ~= astSelected then astSelected = nil end
        astOffset = 0
        rebuildCandidateList()
    end)
    astSearch:SetScript('OnEnterPressed', function() addSelectedAssistant() end)
    astSearch:SetScript('OnEscapePressed', function(self) self:ClearFocus() end)
    astPanel.assignedHeader = astPanel:CreateFontString(nil, 'OVERLAY', 'GameFontNormalSmall')
    astPanel.assignedHeader:SetPoint('TOPLEFT', astPanel, 'TOPLEFT', 12, -160)
    astPanel.assignedHeader:SetText(T('Призначені:'))
    astPanel.rows = {}
    for i = 1, MAX_ASSISTANTS do
        local row = CreateFrame('Frame', nil, astPanel)
        row:SetSize(272, 16)
        row:SetPoint('TOPLEFT', astPanel, 'TOPLEFT', 12, -178 - (i - 1) * 16)
        row.text = row:CreateFontString(nil, 'OVERLAY', 'GameFontHighlightSmall')
        row.text:SetPoint('LEFT', row, 'LEFT', 0, 0)
        row.text:SetWidth(240); row.text:SetJustifyH('LEFT'); row.text:SetWordWrap(false)
        row.remove = action(row, '×', 248, 0, 22, function(self)
            local target = self:GetParent().memberName
            if selected and target then
                Events:RemoveAssistant(selected, target)
                if f.RefreshAssistantsPanel then f:RefreshAssistantsPanel() end
            end
        end, nil, {rounded = true, height = 15})
        row:Hide()
        astPanel.rows[i] = row
    end
    function f:RefreshAssistantsPanel()
        local list = selected and Events:GetAssistants(selected) or {}
        astPanel.title:SetText(string.format(T('Асистенти (%d/%d)'), #list, MAX_ASSISTANTS))
        astAddBtn:SetEnabled(#list < MAX_ASSISTANTS)
        rebuildCandidateList()
        for i = 1, MAX_ASSISTANTS do
            local row = astPanel.rows[i]
            local memberName = list[i]
            if memberName then
                row.memberName = memberName
                row.text:SetText(participantName(memberName, rosterMembers))
                row:Show()
            else
                row.memberName = nil
                row:Hide()
            end
        end
    end
    astPanel.searchInput = astSearch
    astPanel.candidateRows = astCandidateRows
    astPanel.addButton = astAddBtn
    astPanel:Hide()
    f:HookScript('OnHide', function() astPanel:Hide(); if f.reannounce then f.reannounce:SetScript('OnUpdate', nil) end end)
    f.assistantsPanel = astPanel

    -- =========================================================================
    -- 3-Step Event Creation Form (Figma: Івенти — Створити)
    -- =========================================================================
    local editingKey = nil
    local editingMode = nil
    local activity=''
    local autoFilledTitle=nil
    local manualTitle=false
    local settingAutoTitle=false
    local hour,minute=20,0
    local getDate, setDate
    local showAllDungeons = false
    local layoutCreateForm

    local function createStepHeader(num, text, yPos)
        if OldKraken.UIStyle.StepIndicator then
            local s = OldKraken.UIStyle.StepIndicator(f, num, text)
            s:SetPoint('TOPLEFT', f, 'TOPLEFT', 0, yPos)
            return s
        end
        local s = CreateFrame('Frame', nil, f)
        s:SetSize(300, 24); s:SetPoint('TOPLEFT', f, 'TOPLEFT', 0, yPos)
        s.title = s:CreateFontString(nil, 'OVERLAY', 'GameFontNormal')
        s.title:SetPoint('LEFT', s, 'LEFT', 0, 0); s.title:SetText(num .. '. ' .. text)
        function s:SetTitle(v) self.title:SetText(v or '') end
        return s
    end

    f.step1 = createStepHeader(1, T('Тип події'), -103)
    f.step2 = createStepHeader(2, T('Оберіть рейд'), -186)
    f.step3 = createStepHeader(3, T('Деталі'), -362)

    -- Step 3 fields: Row 1 (Назва, Дата, Місць), Row 2 (Час, Опис)
    local titleCaption = f:CreateFontString(nil, 'OVERLAY', 'GameFontNormalSmall')
    titleCaption:SetPoint('TOPLEFT', f, 'TOPLEFT', 0, -388)
    titleCaption:SetText(T('Назва · заповнюється автоматично'))
    if muted then titleCaption:SetTextColor(muted[1], muted[2], muted[3]) end
    f.title = CreateFrame('EditBox', nil, f, 'InputBoxTemplate')
    OldKraken.UIStyle.Input(f.title)
    f.title:SetPoint('TOPLEFT', f, 'TOPLEFT', 0, -406); f.title:SetSize(400, 34)
    f.title:SetAutoFocus(false); f.title:SetTextInsets(10, 10, 0, 0); f.title:SetText('')
    f.title.label = titleCaption
    f.title:SetScript('OnEscapePressed', function(self) self:ClearFocus() end)
    local rawSetTitleText = f.title.SetText
    function f.title:SetText(value)
        rawSetTitleText(self, value)
        if not settingAutoTitle then
            manualTitle = f.creationMode and type(value) == 'string' and value ~= '' and value ~= autoFilledTitle or false
        end
        if f.UpdateSummary then f:UpdateSummary() end
    end

    local function syncAutoTitle()
        if manualTitle and (f.title:GetText() or '') ~= '' then return end
        local nextTitle = (activity ~= '' and activityLabels[activity]) or kinds[currentKind] or ''
        settingAutoTitle = true
        autoFilledTitle = nextTitle
        f.title:SetText(nextTitle)
        settingAutoTitle = false
    end
    f.SyncAutoTitle = syncAutoTitle

    local function highlightDateMissing(missing)
        local colors = OldKraken.UIStyle.Colors or {}
        local edge = missing and (colors.danger or {1, 0.48, 0.43, 1}) or (colors.buttonEdge or {0.20, 0.23, 0.29, 0.85})
        if f.dateButton and type(f.dateButton.borderEdges) == 'table' then
            for _, t in ipairs(f.dateButton.borderEdges) do
                if type(t.SetColorTexture) == 'function' then t:SetColorTexture(edge[1], edge[2], edge[3], edge[4] or 1) end
            end
        end
    end

    function f:UpdateSummary()
        if not self.summaryLine then return end
        local textColor = (OldKraken.UIStyle.Colors and OldKraken.UIStyle.Colors.text) or {0.93, 0.94, 0.96}
        self.summaryLine:SetTextColor(textColor[1], textColor[2], textColor[3])
        if getDate and getDate() then highlightDateMissing(false) end
        local kindName = kinds[currentKind] or currentKind
        local titleText = (self.title:GetText() or '') ~= '' and self.title:GetText() or ((activity ~= '' and activityLabels[activity]) or kindName)
        local day = getDate and getDate()
        local dayPrefix = day and formatDayPrefixFromParts(day.day, day.month, day.year) or nil
        local dateStr = day and (dayPrefix and string.format('%s, %02d:%02d', dayPrefix, hour, minute) or string.format('%02d.%02d.%04d %02d:%02d', day.day, day.month, day.year, hour, minute)) or string.format(T('дату не вибрано %02d:%02d'), hour, minute)
        local sizeNum = math.max(2, math.min(40, tonumber(self.size:GetText()) or 10))
        if titleText == kindName then
            self.summaryLine:SetText(string.format(T('%s · %s · %d місць'), titleText, dateStr, sizeNum))
        else
            self.summaryLine:SetText(string.format(T('%s · %s · %s · %d місць'), kindName, titleText, dateStr, sizeNum))
        end
    end

    f.title:SetScript('OnTextChanged', function(self)
        local value = self:GetText() or ''
        if not settingAutoTitle then
            manualTitle = f.creationMode and value ~= '' and value ~= autoFilledTitle or false
        end
        for _, c in ipairs(f.guildPresetChips or {}) do
            if c.SetActive then c:SetActive(value == c.presetLabel) end
        end
        f:UpdateSummary()
    end)

    getDate, setDate = datePicker(f, function() f:UpdateSummary() end)
    f.SetDate = setDate

    local hourValues,hourLabels={},{}
    for value=0,23 do hourValues[#hourValues+1]=value; hourLabels[value]=string.format('%02d',value) end
    local timeLabel=f:CreateFontString(nil,'OVERLAY','GameFontNormalSmall')
    timeLabel:SetPoint('TOPLEFT',f,'TOPLEFT',0,-452); timeLabel:SetText(T('Час (місцевий)'))
    if muted then timeLabel:SetTextColor(muted[1],muted[2],muted[3]) end
    local minuteLabel=f:CreateFontString(nil,'OVERLAY','GameFontNormalSmall')
    minuteLabel:SetPoint('TOPLEFT',f,'TOPLEFT',43,-479); minuteLabel:SetText(':')
    f.hourMenu=selectMenu(f,'OldKrakenEventsHour',588,-380,82,hourValues,hourLabels,function() return hour end,function(v) hour=v; f:UpdateSummary() end)
    f.minuteMenu=selectMinutes(f,680,-380,function() return minute end,function(v) minute=v; f:UpdateSummary() end)
    f.hourMenu:Hide(); f.minuteMenu:Hide()

    f.hourInput = CreateFrame('EditBox', nil, f, 'InputBoxTemplate')
    OldKraken.UIStyle.Input(f.hourInput)
    f.hourInput:SetPoint('TOPLEFT', f, 'TOPLEFT', 0, -470); f.hourInput:SetSize(40, 34)
    f.hourInput:SetAutoFocus(false); f.hourInput:SetTextInsets(2, 2, 0, 0); f.hourInput:SetJustifyH('CENTER'); f.hourInput:SetText('20')
    if type(f.hourInput.SetMaxLetters) == 'function' then f.hourInput:SetMaxLetters(2) end
    f.minuteInput = CreateFrame('EditBox', nil, f, 'InputBoxTemplate')
    OldKraken.UIStyle.Input(f.minuteInput)
    f.minuteInput:SetPoint('TOPLEFT', f, 'TOPLEFT', 52, -470); f.minuteInput:SetSize(40, 34)
    f.minuteInput:SetAutoFocus(false); f.minuteInput:SetTextInsets(2, 2, 0, 0); f.minuteInput:SetJustifyH('CENTER'); f.minuteInput:SetText('00')
    if type(f.minuteInput.SetMaxLetters) == 'function' then f.minuteInput:SetMaxLetters(2) end
    f.timePresetChips = {}
    local function syncTimeUI(updateInputs)
        if updateInputs then
            if f.hourInput then f.hourInput:SetText(string.format('%02d', hour)) end
            if f.minuteInput then f.minuteInput:SetText(string.format('%02d', minute)) end
        end
        for _, chip in ipairs(f.timePresetChips or {}) do
            if chip.SetActive then chip:SetActive(hour == chip.presetHour and minute == 0) end
        end
    end
    local function setTimeValues(h, m, updateInputs)
        hour = math.max(0, math.min(23, math.floor(tonumber(h) or 0)))
        minute = math.max(0, math.min(59, math.floor(tonumber(m) or 0)))
        syncTimeUI(updateInputs)
        f:UpdateSummary()
    end
    f.hourInput:SetScript('OnEscapePressed', function(self) self:ClearFocus() end)
    f.minuteInput:SetScript('OnEscapePressed', function(self) self:ClearFocus() end)
    f.hourInput:SetScript('OnTextChanged', function(self)
        local n = tonumber(self:GetText())
        if n then setTimeValues(n, minute, false) end
    end)
    f.minuteInput:SetScript('OnTextChanged', function(self)
        local n = tonumber(self:GetText())
        if n then setTimeValues(hour, n, false) end
    end)
    f.hourInput:SetScript('OnEditFocusLost', function() syncTimeUI(true) end)
    f.minuteInput:SetScript('OnEditFocusLost', function() syncTimeUI(true) end)
    if type(f.hourInput.EnableMouseWheel) == 'function' then f.hourInput:EnableMouseWheel(true) end
    f.hourInput:SetScript('OnMouseWheel', function(_, delta)
        if OldKraken.UIHub and OldKraken.UIHub.HandleScaleWheel and OldKraken.UIHub:HandleScaleWheel(delta) then return end
        setTimeValues((hour + (delta > 0 and 1 or -1) + 24) % 24, minute, true)
    end)
    if type(f.minuteInput.EnableMouseWheel) == 'function' then f.minuteInput:EnableMouseWheel(true) end
    f.minuteInput:SetScript('OnMouseWheel', function(_, delta)
        if OldKraken.UIHub and OldKraken.UIHub.HandleScaleWheel and OldKraken.UIHub:HandleScaleWheel(delta) then return end
        setTimeValues(hour, (minute + (delta > 0 and 5 or -5) + 60) % 60, true)
    end)
    for idx, ph in ipairs({19, 20, 21, 22}) do
        local px = 102 + (idx - 1) * 56
        local chip
        if OldKraken.UIStyle.Chip then
            chip = OldKraken.UIStyle.Chip(f, string.format('%02d:00', ph), {width = 50, height = 34, fontSize = 11, rounded = true, center = true, selStyle = true, active = (ph == 20)})
            chip:SetPoint('TOPLEFT', f, 'TOPLEFT', px, -470)
        else
            chip = action(f, string.format('%02d:00', ph), px, -470, 50, function() end, nil, {rounded = true, height = 34})
            function chip:SetActive(a) self.active = a and true or false end
        end
        chip.presetHour = ph
        chip:SetScript('OnClick', function() setTimeValues(ph, 0, true) end)
        f.timePresetChips[idx] = chip
    end

    -- Місць stepper (2-40)
    local sizeCaption = f:CreateFontString(nil, 'OVERLAY', 'GameFontNormalSmall')
    sizeCaption:SetPoint('TOPLEFT', f, 'TOPLEFT', 748, -388); sizeCaption:SetText(T('Місць · 2–40'))
    if muted then sizeCaption:SetTextColor(muted[1], muted[2], muted[3]) end
    f.size = CreateFrame('EditBox', nil, f, 'InputBoxTemplate')
    OldKraken.UIStyle.Input(f.size)
    f.size:SetPoint('TOPLEFT', f, 'TOPLEFT', 788, -406); f.size:SetSize(72, 34)
    f.size:SetAutoFocus(false); f.size:SetJustifyH('CENTER'); f.size:SetText('20')
    f.size.label = sizeCaption
    f.size:SetScript('OnEscapePressed', function(self) self:ClearFocus() end)
    f.size:SetScript('OnTextChanged', function() f:UpdateSummary() end)
    local function stepSize(delta)
        local current = tonumber(f.size:GetText()) or 10
        local nextVal = math.max(2, math.min(40, current + delta))
        f.size:SetText(tostring(nextVal))
        f:UpdateSummary()
    end
    f.sizeMinus = action(f, '-', 748, -406, 36, function() stepSize(-1) end, nil, {rounded = true, height = 34})
    f.sizePlus = action(f, '+', 864, -406, 36, function() stepSize(1) end, nil, {rounded = true, height = 34})

    -- Row 2 right: Опис
    local descCaption = f:CreateFontString(nil, 'OVERLAY', 'GameFontNormalSmall')
    descCaption:SetPoint('TOPLEFT', f, 'TOPLEFT', 344, -452); descCaption:SetText(T('Опис · необов’язково'))
    if muted then descCaption:SetTextColor(muted[1], muted[2], muted[3]) end
    f.description = CreateFrame('EditBox', nil, f, 'InputBoxTemplate')
    OldKraken.UIStyle.Input(f.description)
    f.description:SetPoint('TOPLEFT', f, 'TOPLEFT', 344, -470); f.description:SetSize(556, 34)
    f.description:SetAutoFocus(false); f.description:SetTextInsets(10, 10, 0, 0); f.description:SetText('')
    f.description.label = descCaption
    f.descriptionHint = f.description:CreateFontString(nil, 'OVERLAY', 'GameFontHighlightSmall')
    f.descriptionHint:SetPoint('LEFT', f.description, 'LEFT', 12, 0)
    f.descriptionHint:SetText(T('Збір, вимоги, консумки…'))
    if muted then f.descriptionHint:SetTextColor(muted[1], muted[2], muted[3]) end
    f.description:SetScript('OnEscapePressed', function(self) self:ClearFocus() end)
    f.description:SetScript('OnEditFocusGained', function() if f.descriptionHint then f.descriptionHint:Hide() end end)
    f.description:SetScript('OnEditFocusLost', function(self) if f.descriptionHint then f.descriptionHint:SetShown((self:GetText() or '') == '') end end)
    f.description:SetScript('OnTextChanged', function(self)
        if f.descriptionHint then
            local text = (self and self.GetText and self:GetText()) or (f.description.GetText and f.description:GetText()) or ''
            local focused = self and type(self.HasFocus) == 'function' and self:HasFocus()
            f.descriptionHint:SetShown(not focused and text == '')
        end
    end)

    -- Step 2: Location cards + 'Без конкретної локації' button + 'Усі підземелля'
    local activityButton = f:CreateFontString(nil, 'OVERLAY', 'GameFontHighlightSmall')
    activityButton:SetPoint('TOPLEFT', f, 'TOPLEFT', 210, -190); activityButton:SetSize(280, 20); activityButton:SetJustifyH('LEFT')
    activityButton:Hide()
    f.activityButton = activityButton

    local function chooseActivity(value)
        activity = value
        if value ~= '' then
            for _, entry in ipairs(catalog[currentKind] or {}) do
                if entry.value == value and entry.size and f.size then
                    f.size:SetText(tostring(entry.size))
                    break
                end
            end
        end
        syncAutoTitle()
        activityButton:SetText(value ~= '' and activityLabels[value] or T('Без конкретної локації'))
        if catalog[currentKind] then f:ShowActivityCards() end
        f:UpdateSummary()
    end

    if OldKraken.UIStyle.Chip then
        f.allDungeonsChip = OldKraken.UIStyle.Chip(f, T('Усі підземелля'), {width = 136, height = 28, fontSize = 11, rounded = true, center = true, active = false, selStyle = true})
        f.allDungeonsChip:SetPoint('TOPLEFT', f, 'TOPLEFT', 764, -182)
        f.allDungeonsChip:SetScript('OnClick', function() showAllDungeons = not showAllDungeons; if f.activityCards then f.activityCards.offset = 0 end; f:ShowActivityCards() end)
    else
        f.allDungeonsChip = action(f, T('Усі підземелля'), 764, -182, 136, function() showAllDungeons = not showAllDungeons; if f.activityCards then f.activityCards.offset = 0 end; f:ShowActivityCards() end, nil, {rounded = true, height = 28})
    end
    f.allDungeonsChip:Hide()

    f.guildPresetLabel = f:CreateFontString(nil, 'OVERLAY', 'GameFontNormalSmall')
    f.guildPresetLabel:SetPoint('TOPLEFT', f, 'TOPLEFT', 0, -184); f.guildPresetLabel:SetText(T('Швидкі шаблони (необов’язково)'))
    if muted then f.guildPresetLabel:SetTextColor(muted[1], muted[2], muted[3]) end
    f.guildPresetLabel:Hide()
    f.guildPresetChips = {}
    local guildPresets = {
        {label = T('Зібрання гільдії'), width = 148},
        {label = T('Гільд-банкет / Роздача'), width = 180},
        {label = T('Допомога з квестами'), width = 166},
    }
    local gpx = 0
    for idx, gp in ipairs(guildPresets) do
        local chip
        if OldKraken.UIStyle.Chip then
            chip = OldKraken.UIStyle.Chip(f, gp.label, {width = gp.width, height = 30, fontSize = 11, rounded = true, center = true, selStyle = true, active = false})
            chip:SetPoint('TOPLEFT', f, 'TOPLEFT', gpx, -204)
        else
            chip = action(f, gp.label, gpx, -204, gp.width, function() end, nil, {rounded = true, height = 30})
            function chip:SetActive(a) self.active = a and true or false end
        end
        chip.presetLabel = gp.label
        chip:SetScript('OnClick', function()
            f.title:SetText(gp.label)
            for _, c in ipairs(f.guildPresetChips) do if c.SetActive then c:SetActive(c == chip) end end
            f:UpdateSummary()
        end)
        chip:Hide()
        f.guildPresetChips[idx] = chip
        gpx = gpx + gp.width + 8
    end

    local grid = CreateFrame('Frame', nil, f)
    grid:SetSize(900, 140); grid:SetPoint('TOPLEFT', f, 'TOPLEFT', 0, -216)
    grid:SetFrameLevel(f:GetFrameLevel() + 5); grid:EnableMouse(true); grid:EnableMouseWheel(true)
    grid.heading = f.step2.title
    local clip = CreateFrame('Frame', nil, grid); clip:SetPoint('TOPLEFT', grid, 'TOPLEFT', 0, 0); clip:SetSize(888, 136)
    if clip.SetClipsChildren then pcall(clip.SetClipsChildren, clip, true) end
    local body = CreateFrame('Frame', nil, clip); body:SetSize(888, 1)
    local colors = OldKraken.UIStyle.Colors or {}
    local scrollTrack = grid:CreateTexture(nil, 'BACKGROUND')
    scrollTrack:SetSize(6, 134); scrollTrack:SetPoint('TOPRIGHT', grid, 'TOPRIGHT', 0, 0)
    if scrollTrack.SetColorTexture then scrollTrack:SetColorTexture(unpack(colors.scrollTrack or {0.035, 0.045, 0.068, 0.9})) end
    scrollTrack:Hide()
    local scrollThumb = grid:CreateTexture(nil, 'OVERLAY')
    scrollThumb:SetSize(6, 36); scrollThumb:SetPoint('TOP', scrollTrack, 'TOP', 0, 0)
    if scrollThumb.SetColorTexture then scrollThumb:SetColorTexture(unpack(colors.scrollThumb or {0.34, 0.41, 0.56, 0.95})) end
    scrollThumb:Hide()
    grid.cards = {}; grid.offset = 0; grid.full = 1
    function grid:ScrollTo(value)
        local maxOff = math.max(0, self.full - 136)
        self.offset = math.max(0, math.min(maxOff, value))
        body:ClearAllPoints(); body:SetPoint('TOPLEFT', clip, 'TOPLEFT', 0, self.offset)
        if maxOff > 0 then
            local thumbH = math.max(24, math.floor(134 * 136 / self.full))
            local thumbY = -math.floor((134 - thumbH) * (self.offset / maxOff))
            scrollThumb:SetHeight(thumbH)
            scrollThumb:ClearAllPoints(); scrollThumb:SetPoint('TOP', scrollTrack, 'TOP', 0, thumbY)
            scrollTrack:Show(); scrollThumb:Show()
        else
            scrollTrack:Hide(); scrollThumb:Hide()
        end
    end
    local function wheel(_, delta)
        if OldKraken.UIHub and OldKraken.UIHub.HandleScaleWheel and OldKraken.UIHub:HandleScaleWheel(delta) then return end
        grid:ScrollTo(grid.offset - delta * 70)
    end
    grid:SetScript('OnMouseWheel', wheel); clip:EnableMouseWheel(true); clip:SetScript('OnMouseWheel', wheel)
    f.activityCards = grid
    function f:ShowActivityCards()
        f.step2:SetTitle(currentKind == 'raid' and T('Оберіть рейд') or (currentKind == 'dungeon' and T('Оберіть підземелля') or (currentKind == 'pvp' and T('Поле бою / PvP') or T('Локація'))))
        local width = 288
        local level = type(UnitLevel) == 'function' and tonumber((UnitLevel('player'))) or 0; level = level or 0
        local isDungeon = currentKind == 'dungeon'
        local hasFit = false
        if isDungeon and level > 0 then
            for _, entry in ipairs(catalog.dungeon or {}) do
                if entry.value ~= '' and level >= entry.min - 2 and level <= entry.max + 2 then hasFit = true; break end
            end
        end
        if f.allDungeonsChip then
            f.allDungeonsChip:SetShown(f.creationMode and isDungeon and (level == 0 or hasFit))
            if f.allDungeonsChip.SetActive then f.allDungeonsChip:SetActive(showAllDungeons) end
        end
        local filterByLevel = isDungeon and (not showAllDungeons) and level > 0 and hasFit
        local count = 0
        local gold = OldKraken.UIStyle.Colors and OldKraken.UIStyle.Colors.brandGold
        local items = {{value = '', label = T('Без конкретної локації'), isAny = true}}
        for _, entry in ipairs(catalog[currentKind] or {}) do
            if entry.value ~= '' then
                local fits = currentKind == 'pvp' or level == 0 or (level >= entry.min - 2 and level <= entry.max + 2)
                if (not filterByLevel) or fits or entry.value == activity then
                    items[#items + 1] = entry
                end
            end
        end
        for _, entry in ipairs(items) do
            count = count + 1
            local fits = entry.isAny or currentKind == 'pvp' or level == 0 or (level >= entry.min - 2 and level <= entry.max + 2)
            local card = grid.cards[count]
            if not card then
                card = CreateFrame('Button', nil, body); OldKraken.UIStyle.Button(card)
                card:SetSize(width, 64); card:SetPoint('TOPLEFT', body, 'TOPLEFT', ((count - 1) % 3) * (width + 12), -math.floor((count - 1) / 3) * 70)
                card.art = card:CreateTexture(nil, 'ARTWORK'); card.art:SetSize(44, 44); card.art:SetPoint('TOPLEFT', card, 'TOPLEFT', 11, -10)
                card.title = card:CreateFontString(nil, 'OVERLAY', 'GameFontNormal'); card.title:SetPoint('TOPLEFT', card, 'TOPLEFT', 67, -8); card.title:SetSize(width - 75, 28); card.title:SetJustifyH('LEFT'); card.title:SetWordWrap(true)
                if gold then card.title:SetTextColor(gold[1], gold[2], gold[3]) end
                card.levels = card:CreateFontString(nil, 'OVERLAY', 'GameFontHighlightSmall'); card.levels:SetPoint('BOTTOMLEFT', card, 'BOTTOMLEFT', 67, 8); card.levels:SetWidth(width - 75); card.levels:SetJustifyH('LEFT')
                if muted then card.levels:SetTextColor(muted[1], muted[2], muted[3]) end
                card:SetScript('OnClick', function(self) if self.entry then chooseActivity(self.entry.value) end end)
                card:SetScript('OnEnter', function(self)
                    if GameTooltip and self.entry then
                        GameTooltip:SetOwner(self, 'ANCHOR_RIGHT')
                        GameTooltip:SetText(self.entry.label)
                        if self.entry.isAny then
                            GameTooltip:AddLine(T('Будь-яка локація'), 1, 1, 1, true)
                        elseif self.entry.min and self.entry.max then
                            GameTooltip:AddLine(T('Рекомендовані рівні: ') .. (self.entry.min == self.entry.max and tostring(self.entry.min) or (self.entry.min .. '–' .. self.entry.max)), 1, 1, 1, true)
                        end
                        GameTooltip:Show()
                    end
                end)
                card:SetScript('OnLeave', function() if GameTooltip then GameTooltip:Hide() end end)
                card:EnableMouseWheel(true); card:SetScript('OnMouseWheel', wheel)
                grid.cards[count] = card
            end
            card.entry = entry
            if entry.isAny then
                card.art:SetTexture('Interface\\Icons\\INV_Misc_Map_01')
                card.art:SetDesaturated(false); card.art:SetAlpha(1)
                card.title:SetText(entry.label)
                card.levels:SetText(T('Будь-яка локація'))
            else
                catalog.SetArtwork(card.art, entry.value); card.art:SetDesaturated(not fits); card.art:SetAlpha(fits and 1 or 0.55)
                card.title:SetText(entry.label)
                local lvlText = T('рівень ') .. (entry.min == entry.max and tostring(entry.min) or (entry.min .. '–' .. entry.max))
                if currentKind == 'pvp' and entry.size then
                    lvlText = (entry.min .. '–' .. entry.max) .. ' · ' .. entry.size .. T(' місць')
                elseif fits then
                    lvlText = lvlText .. T('  |cff69dc8cпід ваш рівень|r')
                end
                card.levels:SetText(lvlText)
            end
            if OldKraken.UIStyle.ApplySelection then OldKraken.UIStyle.ApplySelection(card, entry.value == activity) end
            card:UnlockHighlight()
            card:Show()
        end
        for i = count + 1, #grid.cards do grid.cards[i]:Hide(); grid.cards[i].entry = nil end
        local rows = math.ceil(count / 3)
        grid.full = rows > 0 and (rows * 70 - 6) or 1; body:SetHeight(grid.full)
        if grid.kind ~= currentKind then grid.offset = 0; grid.kind = currentKind end
        grid:ScrollTo(grid.offset); grid:Show()
    end
    grid:Hide()
    f:HookScript('OnHide', function() grid:Hide() end)

    -- Step 1: Horizontal event type chips (raid, dungeon, pvp, guild)
    f.kindChips = {}
    local chipOrder = {
        {key = 'raid', label = kinds.raid, width = 80},
        {key = 'dungeon', label = kinds.dungeon, width = 114},
        {key = 'pvp', label = kinds.pvp, width = 76},
        {key = 'guild', label = kinds.guild, width = 128},
    }
    layoutCreateForm = function()
        local shiftY = currentKind == 'guild' and 120 or 0
        f.step3:ClearAllPoints(); f.step3:SetPoint('TOPLEFT', f, 'TOPLEFT', 0, -362 + shiftY)
        f.title.label:ClearAllPoints(); f.title.label:SetPoint('TOPLEFT', f, 'TOPLEFT', 0, -388 + shiftY)
        f.title:ClearAllPoints(); f.title:SetPoint('TOPLEFT', f, 'TOPLEFT', 0, -406 + shiftY)
        f.dateCaption:ClearAllPoints(); f.dateCaption:SetPoint('TOPLEFT', f, 'TOPLEFT', 424, -388 + shiftY)
        if f.quickDateChips then
            local qx = {424, 508}
            for idx, chip in ipairs(f.quickDateChips) do
                chip:ClearAllPoints(); chip:SetPoint('TOPLEFT', f, 'TOPLEFT', qx[idx] or 424, -406 + shiftY)
            end
        end
        f.dateButton:ClearAllPoints(); f.dateButton:SetPoint('TOPLEFT', f, 'TOPLEFT', 586, -406 + shiftY)
        f.size.label:ClearAllPoints(); f.size.label:SetPoint('TOPLEFT', f, 'TOPLEFT', 748, -388 + shiftY)
        f.sizeMinus:ClearAllPoints(); f.sizeMinus:SetPoint('TOPLEFT', f, 'TOPLEFT', 748, -406 + shiftY)
        f.size:ClearAllPoints(); f.size:SetPoint('TOPLEFT', f, 'TOPLEFT', 788, -406 + shiftY)
        f.sizePlus:ClearAllPoints(); f.sizePlus:SetPoint('TOPLEFT', f, 'TOPLEFT', 864, -406 + shiftY)
        timeLabel:ClearAllPoints(); timeLabel:SetPoint('TOPLEFT', f, 'TOPLEFT', 0, -452 + shiftY)
        minuteLabel:ClearAllPoints(); minuteLabel:SetPoint('TOPLEFT', f, 'TOPLEFT', 43, -479 + shiftY)
        f.hourInput:ClearAllPoints(); f.hourInput:SetPoint('TOPLEFT', f, 'TOPLEFT', 0, -470 + shiftY)
        f.minuteInput:ClearAllPoints(); f.minuteInput:SetPoint('TOPLEFT', f, 'TOPLEFT', 52, -470 + shiftY)
        for idx, chip in ipairs(f.timePresetChips or {}) do
            chip:ClearAllPoints(); chip:SetPoint('TOPLEFT', f, 'TOPLEFT', 102 + (idx - 1) * 56, -470 + shiftY)
        end
        f.description.label:ClearAllPoints(); f.description.label:SetPoint('TOPLEFT', f, 'TOPLEFT', 344, -452 + shiftY)
        f.description:ClearAllPoints(); f.description:SetPoint('TOPLEFT', f, 'TOPLEFT', 344, -470 + shiftY)
    end
    local function showActivity()
        local enabled = catalog[currentKind] ~= nil
        for key, chip in pairs(f.kindChips) do
            if chip.SetActive then chip:SetActive(key == currentKind) end
        end
        f.step2:SetShown(f.creationMode and enabled)
        f.step2:SetTitle(currentKind == 'raid' and T('Оберіть рейд') or (currentKind == 'dungeon' and T('Оберіть підземелля') or (currentKind == 'pvp' and T('Поле бою / PvP') or T('Локація'))))
        if f.allDungeonsChip then f.allDungeonsChip:SetShown(f.creationMode and currentKind == 'dungeon') end
        if f.guildPresetLabel then f.guildPresetLabel:SetShown(f.creationMode and not enabled) end
        for _, chip in ipairs(f.guildPresetChips or {}) do
            chip:SetShown(f.creationMode and not enabled)
            if chip.SetActive then chip:SetActive((f.title:GetText() or '') == chip.presetLabel) end
        end
        activityButton:Hide()
        if f.creationMode and enabled then f:ShowActivityCards() else grid:Hide() end
        layoutCreateForm()
        f:UpdateSummary()
    end
    f.ShowActivity = showActivity
    local function defaultSizeForKind(kindKey)
        if kindKey == 'dungeon' then return '5'
        elseif kindKey == 'raid' then return '20'
        end
        return '10'
    end
    local chipX = 0
    for _, item in ipairs(chipOrder) do
        local kindKey = item.key
        local chip
        if OldKraken.UIStyle.Chip then
            chip = OldKraken.UIStyle.Chip(f, item.label, {width = item.width, height = 34, rounded = true, center = true, active = (kindKey == currentKind), selStyle = true})
            chip:SetPoint('TOPLEFT', f, 'TOPLEFT', chipX, -138)
        else
            chip = action(f, item.label, chipX, -138, item.width, function() end, nil, {rounded = true, height = 34})
            function chip:SetActive(a) self.active = a and true or false end
        end
        chip:SetScript('OnClick', function()
            currentKind = kindKey
            activity = ''
            if f.size then f.size:SetText(defaultSizeForKind(kindKey)) end
            syncAutoTitle()
            showActivity()
        end)
        f.kindChips[kindKey] = chip
        chipX = chipX + item.width + 8
    end
    function f:SelectKind(kindKey)
        if not kinds[kindKey] then return false end
        currentKind = kindKey
        activity = ''
        if f.size then f.size:SetText(defaultSizeForKind(kindKey)) end
        syncAutoTitle()
        showActivity()
        return true
    end
    local kindLabels = {}
    for value, label in pairs(kinds) do kindLabels[value] = label end
    f.kindMenu = selectMenu(f, 'OldKrakenEventsKind', 0, -138, 180, {'raid', 'dungeon', 'pvp', 'guild'}, kindLabels, function() return currentKind end, function(v) f:SelectKind(v) end)
    f.kindMenu:Hide()

    -- Sticky bottom summary bar (900 x 64 at 0, -543)
    if OldKraken.UIStyle.PanelFrame then
        f.summaryBar = OldKraken.UIStyle.PanelFrame(f)
    else
        f.summaryBar = CreateFrame('Frame', nil, f)
        OldKraken.UIStyle.Panel(f.summaryBar, 0, 0, 900, 64)
    end
    f.summaryBar:SetSize(900, 64)
    f.summaryBar:SetPoint('TOPLEFT', f, 'TOPLEFT', 0, -543)
    f.summaryLine = f.summaryBar:CreateFontString(nil, 'OVERLAY', 'GameFontHighlight')
    f.summaryLine:SetPoint('LEFT', f.summaryBar, 'LEFT', 17, 0)
    f.summaryLine:SetWidth(445); f.summaryLine:SetJustifyH('LEFT'); f.summaryLine:SetWordWrap(false)

    local staticSeed = nil
    f.includeStaticRoster = true
    f.staticOnlyEvent = false
    f.staticRosterToggle = CreateFrame('Button', nil, f.summaryBar)
    f.staticRosterToggle:SetSize(280, 20)
    f.staticRosterToggle:SetPoint('LEFT', f.summaryBar, 'LEFT', 14, -11)
    f.staticRosterToggle.box = CreateFrame('CheckButton', nil, f.staticRosterToggle, 'UICheckButtonTemplate')
    f.staticRosterToggle.box:SetSize(20, 20)
    f.staticRosterToggle.box:SetPoint('LEFT', f.staticRosterToggle, 'LEFT', 0, 0)
    if f.staticRosterToggle.box.EnableMouse then f.staticRosterToggle.box:EnableMouse(false) end
    f.staticRosterToggle.text = f.staticRosterToggle:CreateFontString(nil, 'OVERLAY', 'GameFontNormalSmall')
    f.staticRosterToggle.text:SetPoint('LEFT', f.staticRosterToggle.box, 'RIGHT', 3, 0)
    f.staticRosterToggle.text:SetJustifyH('LEFT')
    f.staticRosterToggle.text:SetWordWrap(false)
    f.staticRosterToggle:Hide()

    f.staticOnlyToggle = CreateFrame('Button', nil, f.summaryBar)
    f.staticOnlyToggle:SetSize(160, 20)
    f.staticOnlyToggle:SetPoint('LEFT', f.staticRosterToggle, 'RIGHT', 16, 0)
    f.staticOnlyToggle.box = CreateFrame('CheckButton', nil, f.staticOnlyToggle, 'UICheckButtonTemplate')
    f.staticOnlyToggle.box:SetSize(20, 20)
    f.staticOnlyToggle.box:SetPoint('LEFT', f.staticOnlyToggle, 'LEFT', 0, 0)
    if f.staticOnlyToggle.box.EnableMouse then f.staticOnlyToggle.box:EnableMouse(false) end
    f.staticOnlyToggle.text = f.staticOnlyToggle:CreateFontString(nil, 'OVERLAY', 'GameFontNormalSmall')
    f.staticOnlyToggle.text:SetPoint('LEFT', f.staticOnlyToggle.box, 'RIGHT', 3, 0)
    f.staticOnlyToggle.text:SetJustifyH('LEFT')
    f.staticOnlyToggle.text:SetWordWrap(false)
    f.staticOnlyToggle:Hide()

    local function updateStaticRosterUI()
        if not f.summaryLine or not f.staticRosterToggle then return end
        if staticSeed and type(staticSeed.roster) == 'table' and #staticSeed.roster > 0 then
            f.summaryLine:ClearAllPoints()
            f.summaryLine:SetPoint('LEFT', f.summaryBar, 'LEFT', 17, 10)
            f.staticRosterToggle:Show()
            local col = (OldKraken.UIStyle.Colors and OldKraken.UIStyle.Colors.brandGold) or {0.88, 0.69, 0.32}
            local muted = (OldKraken.UIStyle.Colors and OldKraken.UIStyle.Colors.mutedText) or {0.62, 0.66, 0.72}
            local name = staticSeed.staticName or ''
            local mainCount = tonumber(staticSeed.mainCount) or 0
            local resCount = tonumber(staticSeed.reserveCount) or 0
            if f.staticRosterToggle.box and f.staticRosterToggle.box.SetChecked then
                f.staticRosterToggle.box:SetChecked(f.includeStaticRoster == true)
            end
            if f.includeStaticRoster then
                f.staticRosterToggle.text:SetTextColor(col[1], col[2], col[3])
                f.staticRosterToggle.text:SetText(string.format(T('Зі статика «%s»: %d в основі, %d у резерві'), name, mainCount, resCount))
                local rw = f.staticRosterToggle.text.GetStringWidth and f.staticRosterToggle.text:GetStringWidth() or 220
                if rw and rw > 0 then f.staticRosterToggle:SetWidth(math.min(300, math.ceil(rw) + 26)) end
                if f.staticOnlyToggle then
                    f.staticOnlyToggle:ClearAllPoints()
                    f.staticOnlyToggle:SetPoint('LEFT', f.staticRosterToggle, 'RIGHT', 16, 0)
                    f.staticOnlyToggle:Show()
                    if f.staticOnlyToggle.box and f.staticOnlyToggle.box.SetChecked then
                        f.staticOnlyToggle.box:SetChecked(f.staticOnlyEvent == true)
                    end
                    if f.staticOnlyEvent then
                        f.staticOnlyToggle.text:SetTextColor(col[1], col[2], col[3])
                        f.staticOnlyToggle.text:SetText(T('Закритий для статика'))
                    else
                        f.staticOnlyToggle.text:SetTextColor(muted[1], muted[2], muted[3])
                        f.staticOnlyToggle.text:SetText(T('Відкритий для гільдії'))
                    end
                    local ow = f.staticOnlyToggle.text.GetStringWidth and f.staticOnlyToggle.text:GetStringWidth() or 120
                    if ow and ow > 0 then f.staticOnlyToggle:SetWidth(math.min(180, math.ceil(ow) + 26)) end
                end
            else
                f.staticRosterToggle.text:SetTextColor(muted[1], muted[2], muted[3])
                f.staticRosterToggle.text:SetText(string.format(T('Без ростера статика «%s» (натисніть, щоб увімкнути)'), name))
                local rw = f.staticRosterToggle.text.GetStringWidth and f.staticRosterToggle.text:GetStringWidth() or 280
                if rw and rw > 0 then f.staticRosterToggle:SetWidth(math.min(445, math.ceil(rw) + 26)) end
                if f.staticOnlyToggle then f.staticOnlyToggle:Hide() end
            end
        else
            f.summaryLine:ClearAllPoints()
            f.summaryLine:SetPoint('LEFT', f.summaryBar, 'LEFT', 17, 0)
            f.staticRosterToggle:Hide()
            if f.staticOnlyToggle then f.staticOnlyToggle:Hide() end
        end
    end

    f.staticRosterToggle:SetScript('OnClick', function()
        f.includeStaticRoster = not f.includeStaticRoster
        updateStaticRosterUI()
    end)
    f.staticOnlyToggle:SetScript('OnClick', function()
        f.staticOnlyEvent = not f.staticOnlyEvent
        updateStaticRosterUI()
    end)
    f.staticOnlyToggle:SetScript('OnEnter', function(self)
        if not GameTooltip or not staticSeed then return end
        GameTooltip:SetOwner(self, 'ANCHOR_TOP')
        GameTooltip:SetText(T('Доступ для запису'))
        GameTooltip:AddLine(T('У закритій події записуватися можуть лише учасники статика. Після створення ви можете в будь-який момент відкрити донабір у гільдії.'), 0.78, 0.84, 0.92, true)
        GameTooltip:Show()
    end)
    f.staticOnlyToggle:SetScript('OnLeave', function()
        if GameTooltip then GameTooltip:Hide() end
    end)
    f.staticRosterToggle:SetScript('OnEnter', function(self)
        if not GameTooltip or not staticSeed then return end
        GameTooltip:SetOwner(self, 'ANCHOR_TOP')
        GameTooltip:SetText(T('Імпорт ростера зі статика'))
        GameTooltip:AddLine(T('Натисніть, щоб увімкнути або вимкнути автоматичне додавання складу статика в подію (основа → прийняті, резерв → резерв).'), 0.78, 0.84, 0.92, true)
        GameTooltip:Show()
    end)
    f.staticRosterToggle:SetScript('OnLeave', function()
        if GameTooltip then GameTooltip:Hide() end
    end)

    f.announceGuildEnabled = true
    if OldKraken.UIStyle.Chip then
        f.announceGuild = OldKraken.UIStyle.Chip(f.summaryBar, T('Чат гільдії'), {dot = 'success', active = true, width = 112, height = 34, rounded = true})
        f.announceGuild:SetPoint('TOPLEFT', f.summaryBar, 'TOPLEFT', 471, -15)
        f.announceGuild:SetScript('OnClick', function(self)
            f.announceGuildEnabled = not f.announceGuildEnabled
            self:SetActive(f.announceGuildEnabled)
            if self.SetDotColor then self:SetDotColor(f.announceGuildEnabled and 'success' or 'neutral') end
        end)
        f.announceGuild:SetScript('OnEnter', function(self) if GameTooltip then GameTooltip:SetOwner(self, 'ANCHOR_TOP'); GameTooltip:SetText(T('Надіслати анонс у гільд-чат після створення івенту')); GameTooltip:Show() end end)
        f.announceGuild:SetScript('OnLeave', function() if GameTooltip then GameTooltip:Hide() end end)
    end

    local function setNonDescControlsEnabled(enabled)
        local flag = enabled == true
        for _, box in ipairs({f.title, f.size, f.hourInput, f.minuteInput}) do
            if box and box.SetEnabled then box:SetEnabled(flag) end
            if box and box.EnableMouse then box:EnableMouse(flag) end
        end
        for _, btn in ipairs({f.dateButton, f.sizeMinus, f.sizePlus, f.allDungeonsChip}) do
            if btn and btn.SetEnabled then btn:SetEnabled(flag) end
        end
        for _, list in ipairs({f.quickDateChips, f.timePresetChips, f.guildPresetChips}) do
            for _, btn in ipairs(list or {}) do
                if btn and btn.SetEnabled then btn:SetEnabled(flag) end
            end
        end
        for _, menu in ipairs({f.hourMenu, f.minuteMenu}) do
            if menu then
                if flag then
                    if type(UIDropDownMenu_EnableDropDown) == 'function' then
                        UIDropDownMenu_EnableDropDown(menu)
                    elseif menu.SetEnabled then
                        menu:SetEnabled(true)
                    end
                else
                    if type(UIDropDownMenu_DisableDropDown) == 'function' then
                        UIDropDownMenu_DisableDropDown(menu)
                    elseif menu.SetEnabled then
                        menu:SetEnabled(false)
                    end
                end
            end
        end
        for _, chip in pairs(f.kindChips or {}) do
            if chip and chip.SetEnabled then chip:SetEnabled(flag) end
        end
        if f.activityCards and type(f.activityCards.cards) == 'table' then
            for _, card in ipairs(f.activityCards.cards) do
                if card and card.SetEnabled then card:SetEnabled(flag) end
            end
        end
    end

    local function resetDraft()
        editingKey = nil
        editingMode = nil
        staticSeed = nil
        f.includeStaticRoster = true
        f.staticOnlyEvent = false
        updateStaticRosterUI()
        currentKind = 'raid'
        activity = ''
        showAllDungeons = false
        setDate(nil)
        setTimeValues(20, 0, true)
        if f.size then f.size:SetText('20') end
        highlightDateMissing(false)
        if f.assistantsPanel then f.assistantsPanel:Hide() end
        autoFilledTitle = nil
        manualTitle = false
        settingAutoTitle = true
        f.title:SetText('')
        settingAutoTitle = false
        f.description:SetText('')
        if f.descriptionHint then f.descriptionHint:SetShown(false) end
        for _, c in ipairs(f.guildPresetChips or {}) do if c.SetActive then c:SetActive(false) end end
        if f.submit then f.submit:SetText(T('Створити івент')) end
        if f.announceGuild then f.announceGuild:SetShown(true) end
        setNonDescControlsEnabled(true)
        f.creationMode = false
    end
    f.ResetDraft = resetDraft

    local function populateFormFromEvent(e)
        currentKind = kinds[e.kind] and e.kind or 'raid'
        activity = e.activity or ''
        local dt = type(date) == 'function' and date('*t', e.when) or nil
        if dt then
            setDate(dt.day, dt.month, dt.year)
            hour = dt.hour or 0
            minute = dt.min or 0
            if f.hourMenu then UIDropDownMenu_SetText(f.hourMenu, string.format('%02d', hour)) end
            if f.minuteMenu then UIDropDownMenu_SetText(f.minuteMenu, string.format('%02d', minute)) end
            syncTimeUI(true)
        end
        if f.size then f.size:SetText(tostring(e.size or 10)) end
        settingAutoTitle = true
        autoFilledTitle = (activity ~= '' and activityLabels[activity]) or kinds[currentKind] or ''
        f.title:SetText(e.title or '')
        settingAutoTitle = false
        manualTitle = true
        f.description:SetText(e.description or '')
        if f.descriptionHint then f.descriptionHint:SetShown((e.description or '') == '') end
        if f.announceGuild then f.announceGuild:SetShown(false) end
        if f.assistantsPanel then f.assistantsPanel:Hide() end
    end

    function f:OpenEdit(key)
        local e = events[key]
        if not active or not canEditEvent(e, identity) then return false end
        editingKey = key
        editingMode = 'full'
        staticSeed = nil
        f.includeStaticRoster = true
        f.staticOnlyEvent = false
        updateStaticRosterUI()
        populateFormFromEvent(e)
        setNonDescControlsEnabled(true)
        if f.submit then f.submit:SetText(T('Зберегти зміни')) end
        f.creationMode = true
        showActivity()
        refresh()
        return true
    end

    function f:OpenDuplicate(key)
        local e = events[key]
        if not active or type(e) ~= 'table' then return false end
        editingKey = nil
        editingMode = nil
        staticSeed = nil
        f.includeStaticRoster = true
        f.staticOnlyEvent = false
        updateStaticRosterUI()
        populateFormFromEvent(e)
        setDate(nil)
        highlightDateMissing(false)
        setNonDescControlsEnabled(true)
        if f.announceGuild then f.announceGuild:SetShown(true) end
        if f.submit then f.submit:SetText(T('Створити івент')) end
        f.creationMode = true
        showActivity()
        refresh()
        return true
    end

    function f:OpenEditDescription(key)
        local e = events[key]
        if not active or type(e) ~= 'table' or e.owner == identity or not canEditDescription(e, identity) then return false end
        editingKey = key
        editingMode = 'desc'
        staticSeed = nil
        f.includeStaticRoster = true
        f.staticOnlyEvent = false
        updateStaticRosterUI()
        populateFormFromEvent(e)
        if f.submit then f.submit:SetText(T('Зберегти опис')) end
        f.creationMode = true
        showActivity()
        setNonDescControlsEnabled(false)
        refresh()
        setNonDescControlsEnabled(false)
        return true
    end

    function f:OpenFromStatic(seed)
        if not active or type(seed) ~= 'table' then return false end
        resetDraft()
        staticSeed = seed
        f.includeStaticRoster = true
        f.staticOnlyEvent = true
        populateFormFromEvent(seed)
        if seed.when and type(date) == 'function' then
            local dt = date('*t', seed.when)
            if dt then
                setDate(dt.day, dt.month, dt.year)
                setTimeValues(dt.hour or 20, dt.min or 0, true)
            end
        end
        highlightDateMissing(false)
        setNonDescControlsEnabled(true)
        if f.announceGuild then f.announceGuild:SetShown(true) end
        if f.submit then f.submit:SetText(T('Створити івент')) end
        updateStaticRosterUI()
        f.creationMode = true
        showActivity()
        refresh()
        return true
    end

    f.cancelCreate = action(f.summaryBar, T('Скасувати'), 593, -13, 110, function()
        resetDraft()
        refresh()
    end, nil, {rounded = true, height = 38})

    local function showSubmitError(msg)
        chatError(msg)
        if f.summaryLine then
            local d = (OldKraken.UIStyle.Colors and OldKraken.UIStyle.Colors.danger) or {1, 0.48, 0.43, 1}
            f.summaryLine:SetTextColor(d[1], d[2], d[3])
            f.summaryLine:SetText(msg)
        end
    end

    f.submit = action(f.summaryBar, T('Створити івент'), 713, -13, 170, function()
        syncTimeUI(true)
        local day = getDate()
        if not day then
            highlightDateMissing(true)
            showSubmitError(T('Оберіть дату події.'))
            return
        end
        highlightDateMissing(false)
        local when = parseDate(day.day, day.month, day.year, hour, minute)
        if not when then showSubmitError(T('Оберіть коректні дату та місцевий час.')); return end
        if editingKey then
            local targetKey = editingKey
            if editingMode == 'desc' then
                if Events:RequestAssistantDescription(targetKey, f.description:GetText()) then
                    selected = targetKey
                    resetDraft(); refresh()
                    chatInfo(T('Old Kraken: запит на зміну опису поставлено в чергу.'))
                else
                    showSubmitError(T('Не вдалося надіслати опис: перевірте довжину та чи автор онлайн.'))
                end
                return
            end
            if Events:Edit(targetKey, f.title:GetText(), f.description:GetText(), when, currentKind, f.size:GetText(), activity) then
                selected = targetKey
                resetDraft(); refresh()
                chatInfo(T('Old Kraken: зміни події збережено; синхронізацію поставлено в чергу.'))
            else
                showSubmitError(T('Перевірте назву, дату, місця (не менше прийнятих) і права.'))
            end
            return
        end
        local eventTitle = (f.title:GetText() or ''):match('^%s*(.-)%s*$')
        local initialRoster = (staticSeed and f.includeStaticRoster) and staticSeed.roster or nil
        local staticOnly = (staticSeed and f.includeStaticRoster and f.staticOnlyEvent) and true or false
        local sourceStaticId = (staticSeed and f.includeStaticRoster) and staticSeed.staticId or nil
        local created, newKey = Events:Create(f.title:GetText(), f.description:GetText(), when, currentKind, f.size:GetText(), activity, initialRoster, staticOnly, sourceStaticId)
        if created then
            if newKey then selected = newKey end
            if f.announceGuildEnabled and type(IsInGuild) == 'function' and IsInGuild() then
                local createdEvent = newKey and events[newKey] or nil
                local sent, err = sendGuildAnnouncement(eventTitle, when, f.size:GetText(), createdEvent and acceptedCount(createdEvent) or 0, staticOnly)
                if not sent then
                    if err == 'no_api' then
                        chatError(T('|cffff5555Old Kraken|r: API відправки в гільд-чат недоступне.'))
                    else
                        chatError(T('|cffff5555Old Kraken|r: не вдалося надіслати анонс у гільд-чат: ') .. tostring(err))
                    end
                end
            end
            resetDraft(); refresh()
            chatInfo(T('Old Kraken: подію збережено; синхронізацію поставлено в чергу.'))
        else
            showSubmitError(T('Перевірте назву, дату, кількість місць і належність до гільдії.'))
        end
    end, 'primary', {rounded = true, height = 38})

    syncAutoTitle()
    showActivity()

    f.formControls = {
        f.step1, f.step2, f.step3,
        f.kindChips.raid, f.kindChips.dungeon, f.kindChips.pvp, f.kindChips.guild,
        f.allDungeonsChip, f.guildPresetLabel,
        f.guildPresetChips[1], f.guildPresetChips[2], f.guildPresetChips[3],
        f.title, f.title.label, f.dateButton, f.dateCaption,
        f.quickDateChips[1], f.quickDateChips[2],
        timeLabel, minuteLabel, f.hourInput, f.minuteInput,
        f.timePresetChips[1], f.timePresetChips[2], f.timePresetChips[3], f.timePresetChips[4],
        f.size, f.size.label, f.sizeMinus, f.sizePlus,
        f.description, f.description.label,
        f.summaryBar, f.cancelCreate, f.submit,
    }
    f.viewControls={f.empty,f.emptyAction,f.previousPage,f.nextPage,f.pageLabel,scroll,f.join,f.leave,f.cancel,f.reannounce,f.staticToggle,f.staticSyncBtn,f.rotationBtn,f.inviteAll,f.edit,f.editDesc,f.assistantsBtn,f.roleSelector,f.detailPanel,f.signupNote}
    for _, chip in ipairs(f.attChips) do f.viewControls[#f.viewControls + 1] = chip end
    f.SetCreationMode=function(_,value) local nextMode=value==true; if (not nextMode or not f.creationMode) and f.ResetDraft then f:ResetDraft() end; f.creationMode=nextMode; refresh() end
    f:HookScript('OnShow', function()
        refresh()
        if not suppressOpenSync then
            requestSyncOnOpen()
        end
    end)
    f:Hide(); return f
end
function Events:Show()
    if not active then connect() end
    if not active then chatError(T('Old Kraken: календар доступний після входу до гільдії.')); return end
    if OldKraken.UIHub then
        OldKraken.UIHub:ShowPage('events')
    else
        if not window then window=createWindow() end
        window:Show()
    end
    refresh()
    requestSyncOnOpen()
end

function Events:OpenCreateFromStatic(seed)
    if type(seed) ~= 'table' then return false end
    if not active then connect() end
    if not active then chatError(T('Old Kraken: календар доступний після входу до гільдії.')); return false end
    if OldKraken.UIHub then
        OldKraken.UIHub:ShowPage('events')
    else
        if not window then window = createWindow() end
        window:Show()
    end
    if not window or type(window.OpenFromStatic) ~= 'function' then return false end
    return window:OpenFromStatic(seed)
end

function Events:ShowEvent(key)
    if window then window.creationMode=false end
    if events[key] and not events[key].cancelled then selected=key end
    self:Show()
end
function Events:ShowReadOnly(key)
    if window then window.creationMode=false end
    if key and events[key] and not events[key].cancelled then selected=key end
    local prevSuppress=suppressOpenSync
    suppressOpenSync=true
    local ok,err
    if OldKraken.UIHub then
        ok,err=pcall(OldKraken.UIHub.ShowPage,OldKraken.UIHub,'events')
    else
        if not window then
            ok,err=pcall(createWindow)
            if ok then window=err end
        else
            ok=true
        end
        if ok and window then
            ok,err=pcall(window.Show,window)
        end
    end
    suppressOpenSync=prevSuppress
    if not ok then error(err) end
    if window then refresh() end
end
function Events:GetUpcomingCached(limit)
    if not active or type(events)~='table' then return 0,{} end
    local now=type(GetServerTime)=='function' and GetServerTime() or 0
    local maxItems=tonumber(limit) or 3
    local list={}
    for k,e in pairs(events) do
        if type(e)=='table' and not e.cancelled and type(e.when)=='number' and e.when>=now then
            list[#list+1]={
                key=k,
                title=self:DisplayTitle(e),
                when=e.when,
                kind=e.kind,
                size=tonumber(e.size) or 0,
                accepted=acceptedCount(e),
                relayed=e.relayed==true,
                activity=e.activity,
            }
        end
    end
    table.sort(list,function(a,b)
        if a.when~=b.when then return a.when<b.when end
        return tostring(a.title or '')<tostring(b.title or '')
    end)
    local out={}
    for i=1,math.min(#list,maxItems) do out[i]=list[i] end
    return #list,out
end
if OldKraken.UIHub then
    OldKraken.UIHub:RegisterPage('events', 'Івенти', '04', function(parent)
        if not active and not suppressOpenSync then connect() end
        if not window then window=createWindow(parent) end
        return window
    end)
end
function Events:GetRelayDiagnostics()
    local snapshot={}
    for reason,value in pairs(relayStats) do snapshot[reason]=value end
    return snapshot
end

function Events:PrintRelayDiagnostics()
    local s=self:GetRelayDiagnostics()
    chatInfo('|cff2ec4b6Old Kraken|r: Guild Events relay diagnostics (session counters)')
    for _,reason in ipairs({'invalid_payload','rejected_relay_cancelled','rejected_relay_sender','rejected_relay_mismatch','rejected_relay_stale','rejected_relay_equivocation','rejected_direct_stale','rejected_direct_equivocation','rejected_capacity'}) do
        -- Indented diagnostic sub-lines intentionally omit the addon prefix.
        print('  '..reason..': '..s[reason])
    end
end

function Events:AlertsEnabled()
    local settings=OldKraken.DB and OldKraken.DB.settings
    return type(settings)=='table' and settings.guildEventNotifications~=false
end
function Events:SetAlertsEnabled(enabled)
    local settings=OldKraken.DB and OldKraken.DB.settings
    if type(settings)~='table' then return false end
    settings.guildEventNotifications=enabled and true or false
    OldKraken:Fire('GUILD_EVENTS_ALERT_SETTING'); return true
end

OldKraken:On('GUILD_EVENTS_CHANGED',refresh)

if OldKraken.LocalizeTable then
    OldKraken.LocalizeTable(kinds)
    OldKraken.LocalizeTable(roles)
    OldKraken.LocalizeTable(statuses)
    OldKraken.LocalizeTable(activityLabels)
    OldKraken.LocalizeTable(StaticPopupDialogs.OLDKRAKEN_EVENT_DELETE)
end
