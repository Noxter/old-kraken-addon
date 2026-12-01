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
local active, identity, profile, storage = false, nil, nil, nil
local events, directEvents, relayEvents, dirty, intents, newDirty, relayDirty, astDirty = {}, {}, {}, {}, {}, {}, {}, {}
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
for _,options in ipairs({catalog.dungeon,catalog.raid,catalog.legacy and catalog.legacy.dungeon,catalog.legacy and catalog.legacy.raid}) do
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
local function encode(e)
    local names = {}; for name in pairs(e.people) do names[#names+1] = name end
    table.sort(names)
    local f = {e.id,e.owner,e.rev,e.when,e.kind,e.size,e.cancelled and '1' or '0',e.title,e.description,#names}
    for _, name in ipairs(names) do f[#f+1]=name; f[#f+1]=e.people[name] end
    f[#f+1]=e.activity or ''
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
        or not validText(description,0,400) or not n or n % 1 ~= 0 or n < 0 or n > 100 or (#f ~= 10 + n*2 and #f ~= 11 + n*2 and #f ~= 12 + n*2) then return nil end
    local activity=f[11+n*2] or ''
    if not validActivity(kind,activity) then return nil end
    local codes=f[12+n*2]
    if codes and (#codes~=n or codes:find('[^PARD]')) then return nil end
    local people,personStatuses = {},{}
    for i=1,n do
        local name, role = f[9+i*2], f[10+i*2]
        if not validText(name,1,128) or not roles[role] or people[name] then return nil end
        people[name] = role
        personStatuses[name]=codes and codeStatus[codes:sub(i,i)] or 'accepted'
    end
    local e={id=id,owner=owner,rev=rev,when=when,kind=kind,size=size,cancelled=cancelled=='1',title=title,description=description,people=people,statuses=personStatuses,activity=activity}
    if acceptedCount(e)>size then return nil end
    return e
end
local function fire() OldKraken:Fire('GUILD_EVENTS_CHANGED') end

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
        if direct and (direct.when~=e.when or direct.kind~=e.kind or direct.title~=e.title
            or direct.description~=e.description or direct.size~=e.size or direct.activity~=e.activity) then relayStats.rejected_relay_mismatch=relayStats.rejected_relay_mismatch+1; return end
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
            local intent = intents[key]
            if intent and ((intent.role == 'leave' and not old.people[identity])
                or (intent.role ~= 'leave' and old.people[identity] == intent.role and old.statuses[identity] ~= 'rejected')
                or old.cancelled) then
                intents[key] = nil; save(); fire()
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
    directEvents[key] = e
    events[key] = e
    -- Any direct owner snapshot supersedes the cached relay, even if its
    -- untrusted revision number is larger than the owner's current revision.
    relayEvents[key], storage.relays[key] = nil, nil

    local intent = intents[key]
    if intent and ((intent.role == 'leave' and not e.people[identity])
        or (intent.role ~= 'leave' and e.people[identity] == intent.role and e.statuses[identity] ~= 'rejected')
        or e.cancelled) then intents[key] = nil end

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
        if age and age>=0 and age<=120 then OldKraken:Fire('GUILD_EVENTS_NEW',key,e) end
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
local function updateSignup(sender, owner, id, role, version)
    local key = eventKey(owner,id)
    local e = events[key]
    if not e or e.owner ~= identity or e.cancelled or not validText(sender,1,128)
        or (role ~= 'leave' and not roles[role]) or not version or version % 1 ~= 0 or version < 1 or version > 9000000000000000 then return end
    if role~='leave' and not canPerformRole(sender,role) then return end
    e.versions = e.versions or {}
    if e.versions[sender] and e.versions[sender] >= version then dirty[key]=true; return end
    if not e.versions[sender] and count(e.versions) >= 200 then return end
    if role ~= 'leave' and not e.people[sender] and count(e.people) >= 100 then return end
    local previous = e.people[sender]
    local previousStatus=e.statuses[sender]
    if e.rev >= 2147483647 then return end
    e.people[sender] = role ~= 'leave' and role or nil
    e.statuses[sender] = role~='leave' and (sender==identity and 'accepted' or ((previousStatus and previousStatus~='rejected') and previousStatus or 'pending')) or nil
    if sender==identity and e.statuses[sender]=='accepted' and acceptedCount(e)>e.size then e.people[sender],e.statuses[sender]=previous,previousStatus; return end
    e.rev = e.rev + 1
    if #encode(e) > 2560 then e.people[sender],e.statuses[sender] = previous,previousStatus; e.rev = e.rev - 1; return end
    e.versions[sender] = version
    dirty[key] = true
    if sender == identity then intents[key] = nil end
    save(); fire()
    if sender ~= identity and role ~= 'leave' and (not previous or previousStatus=='rejected') then
        OldKraken:Fire('GUILD_EVENTS_NEW_SIGNUP',key,e,sender,role)
    end
    return true
end
comm:RegisterHandler('CEVRSVP', function(sender, _, payload)
    if not active then return end
    local f = codec._unpackFields(payload,5)
    if not f or (#f~=4 and #f~=5) or f[1]~=identity or not validID(f[2]) then return end
    if f[5] then
        if not f[5]:match('^[01][01][01]$') then return end
        local available=codec:GetGameRoles(sender) or {tank=f[5]:sub(1,1)=='1',healer=f[5]:sub(2,2)=='1',dps=f[5]:sub(3,3)=='1'}
        if f[3]~='leave' and f[3]~='flex' and not available[f[3]] then return end
        codec.roleCapabilities=codec.roleCapabilities or {}; codec.roleCapabilities[sender]=available
    end
    updateSignup(sender,f[1],f[2],f[3],tonumber(f[4]))
end)
comm:RegisterHandler('CEVQUERY', function(_, _, payload)
    if not active or payload ~= '' then return end
    local now = GetTime(); if now - lastQuery < 20 then return end; lastQuery = now
    for key,e in pairs(events) do
        if e.owner == identity then
            dirty[key]=true
            if (e.assistantRev or 0) > 0 or (type(e.assistants) == 'table' and next(e.assistants) ~= nil) then
                astDirty[key] = true
            end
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

local function sendGuildAnnouncement(title, when, size)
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
    local sizePart = (maxSize and maxSize > 0) and (' (' .. maxSize .. T(' місць)')) or ''
    local msg = (T('[Old Kraken] Івент: ') .. cleanTitle .. ' · ' .. date('%d.%m %H:%M', when) .. sizePart .. ' — /okr'):gsub('|c%x%x%x%x%x%x%x%x', ''):gsub('|r', '')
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

function Events:Create(title, description, when, kind, size, activity)
    if not active or count(events) >= 100 then return false end
    local validSize, validAct = validateEventFields(title, description, when, kind, size, activity)
    if not validSize then return false end
    sequence=sequence+1
    local id=tostring(GetServerTime())..'-'..tostring(math.random(100000,999999))..'-'..sequence
    local e={id=id,owner=identity,rev=1,when=when,kind=kind,size=validSize,cancelled=false,title=title,description=description,people={},statuses={},versions={},activity=validAct,assistants={},assistantRev=0}
    local key=eventKey(identity,id); events[key]=e; directEvents[key]=e; dirty[key]=true; newDirty[key]=true; save(); fire()
    if comm:SendProtocol('CVNEW', encode(e)) then dirty[key], newDirty[key] = nil, nil end
    return true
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
            if not ok or result==false then raidInvites=nil; chatError(T('Old Kraken: не вдалося надіслати запрошення в рейд.')); return end
            if not inRaid then job.sentSolo=job.sentSolo+1 end
            return
        end
    end
    if inRaid then raidInvites=nil end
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
    local removed={}
    local function shorten(s)
        local last=#s; while last>0 and s:byte(last)>=128 and s:byte(last)<=191 do last=last-1 end
        return s:sub(1,last-1)
    end
    while #encode(e)>2560 and #e.description>0 do e.description=shorten(e.description) end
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
        for name,entry in pairs(removed) do e.people[name],e.statuses[name]=entry.role,entry.status end
        return false
    end
    return true
end
function Events:Cancel(key)
    local e=events[key]; if not active or not e or e.owner~=identity or e.cancelled or e.rev>=2147483647 then return false end
    e.cancelled=true; e.rev=e.rev+1
    if not fitCancellation(e) then e.cancelled=false; e.rev=e.rev-1; return false end
    dirty[key]=true; save(); fire(); return true
end
function Events:Signup(key, role)
    local e=events[key]
    if not active or not e or e.relayed or e.cancelled or (role~='leave' and not roles[role]) then return false end
    if role~='leave' and not canPerformRole(identity,role) then return false end
    if role~='leave' and e.owner==identity and e.statuses[identity]~='accepted' and acceptedCount(e)>=e.size then return false end
    sequence=math.max(sequence+1,GetServerTime()*1000)
    local intent={role=role,version=sequence}
    if e.owner==identity then
        if not updateSignup(identity,e.owner,e.id,role,intent.version) then return false end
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
    local ok, err = sendGuildAnnouncement(e.title, e.when, e.size)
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
        active,identity,profile,storage=false,nil,nil,nil; events,directEvents,relayEvents,dirty,intents,newDirty,relayDirty,astDirty={}, {}, {}, {}, {}, {}, {}, {}; assistantSeen,actRate={},{}; selected=nil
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
    events,directEvents,relayEvents,dirty,intents,newDirty,relayDirty,astDirty={}, {}, {}, {}, {}, {}, {}, {}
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
                    events[k]=valid; directEvents[k]=valid; dirty[k]=true
                    if valid.assistantRev > 0 or next(valid.assistants) ~= nil then astDirty[k] = true end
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
            if type(k)=='string' and #k<=193 and type(v)=='table' and (v.role=='leave' or roles[v.role]) and type(v.version)=='number' and v.version>0 and v.version<9000000000000000 then intents[k]={role=v.role,version=v.version} end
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
local function runEventsTick()
    if not active then connect(); return end
    local name,guild=character(),type(GetGuildInfo)=='function' and GetGuildInfo('player')
    local realm=resolveRealm()
    if name~=identity or not validText(guild,1,128) or not validRealm(realm) or (realm..'\001'..guild..'\001'..name)~=profile then active=false; connect(); return end
    local removed = false
    for key,e in pairs(events) do
        if e.when < GetServerTime()-172800 then events[key],directEvents[key],relayEvents[key],dirty[key],intents[key],newDirty[key],relayDirty[key],storage.relays[key]=nil,nil,nil,nil,nil,nil,nil,nil; removed=true end
    end
    if removed then save(); fire() end
    local now=GetTime()
    if now>=nextRetry then
        if comm:SendProtocol('CEVQUERY','') then nextRetry=now+180 end
        for key in pairs(intents) do
            local e=events[key]; local intent=intents[key]
            if e and e.owner~=identity then
                local fields={e.owner,e.id,intent.role,string.format('%.0f',intent.version)}
                fields[5]=codec:RoleCapabilityCode()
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
local function datePicker(parent, onChanged)
    local chosen, month, year
    local caption=parent:CreateFontString(nil,'OVERLAY','GameFontNormalSmall')
    caption:SetPoint('TOPLEFT',parent,'TOPLEFT',426,-359); caption:SetText(T('Дата'))
    local muted=OldKraken.UIStyle.Colors and OldKraken.UIStyle.Colors.mutedText
    if muted then caption:SetTextColor(muted[1],muted[2],muted[3]) end
    local button=action(parent,T('Обрати дату'),426,-380,150,function() end)
    button:SetHeight(34)
    parent.dateButton=button; parent.dateCaption=caption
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
        local first=date('*t',time({year=year,month=month,day=1,hour=12}))
        local following=month==12 and 1 or month+1
        local followingYear=month==12 and year+1 or year
        local last=date('*t',time({year=followingYear,month=following,day=1,hour=12})-86400).day
        local offset=(first.wday+5)%7
        for i,cell in ipairs(cells) do
            local day=i-offset
            if day>0 and day<=last then
                cell.day=day; cell:SetText(day); cell:Show()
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
            chosen={day=self.day,month=month,year=year}; button:SetText(string.format('%02d.%02d.%04d',chosen.day,chosen.month,chosen.year)); popup:Hide()
            if onChanged then onChanged() end
        end)
        cells[i]=cell
    end
    button:SetScript('OnClick',function()
        if popup:IsShown() then popup:Hide(); return end
        local current=chosen or date('*t'); month,year=current.month,current.year; render(); popup:Show()
    end)
    popup:Hide()
    parent:HookScript('OnHide',function() popup:Hide() end)
    return function() return chosen end, function(d, m, y)
        chosen = {day = d, month = m, year = y}
        button:SetText(string.format('%02d.%02d.%04d', d, m, y))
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
    text:SetFont(font,size,'OUTLINE')
    text:SetShadowColor(0,0,0,0.9); text:SetShadowOffset(1,-1)
end
local function largeRoleIcon(role,size)
    return ((catalog.roleIcons[role] or ''):gsub(':16:16:',':'..size..':'..size..':',1))
end
local function roleColumnText(e,classes,role)
    local count=0
    for name,memberRole in pairs(e.people) do
        if memberRole==role and (e.statuses[name] or 'accepted')=='accepted' then count=count+1 end
    end
    local labels={tank=T('Танки'),healer=T('Лікарі'),dps='DPS',flex=T('Інші')}
    return largeRoleIcon(role,16)..' |c'..roleColors[role]..labels[role]..' ('..count..')|r',count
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
        return
    end
    for _,control in ipairs(window.viewControls) do control:Show() end
    if window.datePopup then window.datePopup:Hide() end
    window.activityCards:Hide()
    local list={}
    for key,e in pairs(events) do if not e.cancelled and e.when>=GetServerTime()-172800 then list[#list+1]={key=key,event=e} end end
    table.sort(list,function(a,b) if a.event.when~=b.event.when then return a.event.when<b.event.when end return a.key<b.key end)
    local pageCount=math.max(1,math.ceil(#list/EVENTS_PER_PAGE))
    page=math.max(1,math.min(page,pageCount))
    window.visible=list
    window.pageLabel:SetText(page..' / '..pageCount)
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
            row.meta:SetText((kinds[e.kind] or e.kind)..' · '..acceptedCount(e)..'/'..e.size)
            if row.date then row.date:SetText(date('%d.%m %H:%M',e.when)) end
            if OldKraken.UIStyle.ApplySelection then OldKraken.UIStyle.ApplySelection(row, selected==entry.key) end
            if selected==entry.key then row:LockHighlight() else row:UnlockHighlight() end
            row:Show(); row.delete:SetShown(e.owner==identity)
            if row.delete.SetAlpha then row.delete:SetAlpha(0) end
        else row:UnlockHighlight(); row.delete:Hide(); row:Hide() end
    end
    local e=selected and events[selected]
    for _,row in ipairs(window.signupRows) do row:Hide() end
    if e and not e.cancelled then
        local classes=participantClasses()
        if window.filterEvent~=selected then window.filterEvent=selected; window.roleFilter=false end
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
        window.detailsTitle:SetText(displayEventTitle(e)); window.detailsTitle:Show()
        window.details:ClearAllPoints(); window.details:SetPoint('TOPLEFT',window.detailsTitle,'BOTTOMLEFT',0,-8)
        local description=e.description~='' and (T('\n\n|cff9ba9bcОпис:|r\n')..e.description) or ''
        local activity=kinds[e.kind]..(e.activity~='' and ' · '..(activityLabels[e.activity] or e.activity) or '')
        local astList = Events:GetAssistants(selected)
        local astColored = {}
        for i = 1, #astList do astColored[i] = participantName(astList[i], classes) end
        local assistantsLine = #astColored > 0 and (T('\n|cff9ba9bcАсистенти:|r ') .. table.concat(astColored, ', ')) or ''
        window.details:SetText(T('|cff9ba9bcПодія:|r ')..activity..T('\n|cff9ba9bcДата:|r |cffffd35a')..date('%d.%m.%Y %H:%M',e.when)..T('|r\n|cff9ba9bcАвтор:|r |cff9bcaff')..e.owner..T('|r\n|cff9ba9bcПрийнято:|r |cff69dc8c')..acceptedCount(e)..'/'..e.size..'|r'..assistantsLine..(e.relayed and T('\n|cffffc36bСтан отримано через гільдію|r') or '')..description..(pending and T('\n\n|cffffc36bОчікується доставка автору|r') or ''))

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
        window.roleSummary:SetText(T('Склад за ролями')); window.roleSummary:Show()
        local columnHeight=0
        for i,role in ipairs({'tank','healer','dps'}) do
            local column=window.roleColumns[i]
            column:ClearAllPoints(); column:SetPoint('TOPLEFT',window.roleSummary,'BOTTOMLEFT',(i-1)*window.detailsWidth/3,-8)
            local text=roleColumnText(e,classes,role)
            column:SetText(text); column:Show()
            local button=window.roleButtons[i]
            button:SetSize(window.detailsWidth/3-7,math.max(30,column:GetStringHeight()))
            button:SetShown(true)
            if window.roleFilter==role then button:LockHighlight() else button:UnlockHighlight() end
            columnHeight=math.max(columnHeight,column:GetStringHeight())
        end
        local flexText,flexCount=roleColumnText(e,classes,'flex')
        window.roleFlex:ClearAllPoints(); window.roleFlex:SetPoint('TOPLEFT',window.roleSummary,'BOTTOMLEFT',0,-columnHeight-16)
        window.roleFlex:SetText(flexText); window.roleFlex:SetShown(flexCount>0)
        window.flexButton:SetShown(flexCount>0); window.flexButton:SetHeight(math.max(30,window.roleFlex:GetStringHeight()))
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
                    row=CreateFrame('Frame',nil,window.detailsContent); row:SetSize(window.detailsWidth,32)
                    row.label=row:CreateFontString(nil,'OVERLAY','GameFontHighlight'); row.label:SetPoint('TOPLEFT',row,'TOPLEFT',0,0); row.label:SetSize(window.detailsWidth-224,26); row.label:SetJustifyH('LEFT'); row.label:SetWordWrap(false); readableFont(row.label,14)
                    row.roleStatus=row:CreateFontString(nil,'OVERLAY','GameFontHighlight'); row.roleStatus:SetPoint('TOPLEFT',row,'TOPLEFT',window.detailsWidth-218,-3); row.roleStatus:SetSize(30,28); row.roleStatus:SetJustifyH('LEFT'); row.roleStatus:SetWordWrap(false)
                    row.hover=CreateFrame('Frame',nil,row); row.hover:SetPoint('TOPLEFT'); row.hover:SetSize(window.detailsWidth-118,30); row.hover:EnableMouse(true)
                    row.hover:SetScript('OnEnter',function(self) if GameTooltip and self.tooltipName then GameTooltip:SetOwner(self,'ANCHOR_RIGHT'); GameTooltip:SetText(self.tooltipName); GameTooltip:AddLine(self.tooltipStatus,1,1,1,true); GameTooltip:Show() end end)
                    row.hover:SetScript('OnLeave',function() if GameTooltip then GameTooltip:Hide() end end)
                    row.accept=action(row,T('Прийняти'),0,-40,24,function(self)
                        local target = self:GetParent().member
                        local ev = selected and events[selected]
                        if ev and ev.owner == identity then
                            if not Events:Decide(selected,target,'accepted') then chatError(T('Old Kraken: не вдалося прийняти учасника; перевірте вільні місця.')) end
                        elseif not Events:RequestAssistantDecision(selected, target, 'accepted') then
                            chatError(T('Old Kraken: не вдалося надіслати дію автору події; перевірте, чи автор онлайн.'))
                        end
                    end,nil,{rounded=true,capWidth=4,height=24})
                    row.reserve=action(row,T('Резерв'),100,-40,24,function(self)
                        local target = self:GetParent().member
                        local ev = selected and events[selected]
                        if ev and ev.owner == identity then
                            Events:Decide(selected,target,'reserve')
                        elseif not Events:RequestAssistantDecision(selected, target, 'reserve') then
                            chatError(T('Old Kraken: не вдалося надіслати дію автору події; перевірте, чи автор онлайн.'))
                        end
                    end,nil,{rounded=true,capWidth=4,height=24})
                    row.reject=action(row,T('Відхилити'),200,-40,24,function(self)
                        local target = self:GetParent().member
                        local ev = selected and events[selected]
                        if ev and ev.owner == identity then
                            Events:Decide(selected,target,'rejected')
                        elseif not Events:RequestAssistantDecision(selected, target, 'rejected') then
                            chatError(T('Old Kraken: не вдалося надіслати дію автору події; перевірте, чи автор онлайн.'))
                        end
                    end,nil,{rounded=true,capWidth=4,height=24})
                    row.invite=action(row,T('Інвайт у рейд'),0,-68,24,function(self) Events:InviteMember(selected,self:GetParent().member) end,'primary',{rounded=true,capWidth=4,height=24})
                    local left=window.detailsWidth-112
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
                    row.stateText:SetPoint('TOPLEFT',row,'TOPLEFT',window.detailsWidth-186,-5); row.stateText:SetSize(70,20); row.stateText:SetJustifyH('LEFT'); row.stateText:SetWordWrap(false); readableFont(row.stateText,12)
                    window.signupRows[i]=row
                end
                row.member=name; row:ClearAllPoints(); row:SetPoint('TOPLEFT',window.detailsContent,'TOPLEFT',0,-height-(i-1)*32)
                local role=e.people[name]
                local st=e.statuses[name] or 'accepted'
                row.label:SetText(participantName(name,classes)); row.roleStatus:SetText(largeRoleIcon(role,26))
                local tint=statusColors[st] or statusColors.pending
                row.stateText:SetText('|c'..tint..(statuses[st] or st)..'|r')
                local specText=memberSpecText(name)
                row.hover.tooltipName=participantName(name,classes); row.hover.tooltipStatus=participantRoleStatus(role,e.statuses[name])..(specText and (T('\nСпеціалізація: ')..specText) or '')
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
        local detailsScrollBar = _G.OldKrakenEventsDetailsScrollScrollBar
        if detailsScrollBar and detailsScrollBar.SetShown then detailsScrollBar:SetShown(#names > 5) end
        window.detailsContent:SetHeight(math.max(250,height+8))
        window.inviteAll:SetShown(own and e.kind=='raid')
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
        local canJoin=not e.relayed and not pending and (not e.people[identity] or e.statuses[identity]=='rejected')
        window.join:SetShown(canJoin)
        window.roleSelector:SetShown(canJoin)
        if canJoin then
            if currentRole ~= '' and canPerformRole(identity, currentRole) then window.join:Enable() else window.join:Disable() end
        end
        window.leave:SetShown(not e.relayed and ((pending and pending.role~='leave') or (not pending and e.people[identity] ~= nil and e.statuses[identity]~='rejected')))
        window.cancel:SetShown(e.owner==identity)
        if window.leaveBaseX and window.leaveY then
            window.leave:ClearAllPoints()
            if window.cancel:IsShown() then
                window.join:SetWidth(116)
                if canJoin then
                    window.leave:SetPoint('TOPLEFT', window, 'TOPLEFT', window.leaveBaseX + 140, window.leaveY)
                    window.leave:SetWidth(116)
                else
                    window.leave:SetPoint('TOPLEFT', window, 'TOPLEFT', window.leaveBaseX, window.leaveY)
                    window.leave:SetWidth(256)
                end
            else
                window.join:SetWidth(260)
                if canJoin then
                    window.leave:SetPoint('TOPLEFT', window, 'TOPLEFT', window.leaveBaseX + 140, window.leaveY)
                    window.leave:SetWidth(260)
                else
                    window.leave:SetPoint('TOPLEFT', window, 'TOPLEFT', window.leaveBaseX, window.leaveY)
                    window.leave:SetWidth(window.detailsWidth)
                end
            end
        end
    else
        if window.detailsDivider then window.detailsDivider:Hide() end
        if window.participantsDivider then window.participantsDivider:Hide() end
        window.roleSummary:Hide(); window.roleFlex:Hide(); window.flexButton:Hide(); for _,button in ipairs(window.roleButtons) do button:Hide() end; for _,column in ipairs(window.roleColumns) do column:Hide() end
        window.participantHeader:Hide(); window.detailsTitle:Hide(); window.details:ClearAllPoints(); window.details:SetPoint('TOPLEFT',window.detailsContent,'TOPLEFT',0,0)
        window.details:SetText(T('Оберіть подію зі списку.')); window.inviteAll:Hide(); if window.edit then window.edit:Hide() end; if window.assistantsBtn then window.assistantsBtn:Hide() end; if window.assistantsPanel then window.assistantsPanel:Hide() end; if window.editDesc then window.editDesc:Hide() end; if window.reannounce then window.reannounce:Hide(); window.reannounce:SetScript('OnUpdate', nil) end; window.cancel:Hide(); window.join:Hide(); window.leave:Hide(); window.roleSelector:Hide()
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
    if OldKraken.BindGuildTitle then OldKraken.BindGuildTitle(f, T('Події гільдії')) end

    -- Right-side header controls (shared left title 'Івенти' belongs to UIHub)
    f.alertButton=action(f,T('Сповіщення: увімк.'),732,0,168,function() Events:SetAlertsEnabled(not Events:AlertsEnabled()); refresh() end)
    f.alertButton:SetHeight(31)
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

    f.empty=f:CreateFontString(nil,'OVERLAY','GameFontHighlight'); f.empty:SetPoint('TOPLEFT',f,'TOPLEFT',18,-105); f.empty:SetWidth(embedded and 400 or 365); f.empty:SetJustifyH('LEFT'); f.empty:SetText(T('Найближчих подій немає. Заплануйте першу подію для гільдії.'))
    f.emptyAction=action(f,T('Створити подію'),18,-148,150,function() if f.ResetDraft then f:ResetDraft() end; f.creationMode=true; refresh(); if f.title then f.title:SetFocus() end end,'primary')
    f.eventRows=rows
    for i=1,EVENTS_PER_PAGE do
        local index=i
        rows[i]=action(f,'',0,-103-(i-1)*77,embedded and 450 or 420,function() local entry=f.visible and f.visible[(page-1)*EVENTS_PER_PAGE+index]; if entry then selected=entry.key; refresh() end end)
        rows[i]:SetHeight(70)
        rows[i].art=rows[i]:CreateTexture(nil,'ARTWORK'); rows[i].art:SetPoint('TOPLEFT',rows[i],'TOPLEFT',10,-11); rows[i].art:SetSize(48,48)
        rows[i].title=rows[i]:CreateFontString(nil,'OVERLAY','GameFontNormal'); rows[i].title:SetPoint('TOPLEFT',rows[i],'TOPLEFT',68,-10); rows[i].title:SetWidth(embedded and 272 or 242); rows[i].title:SetJustifyH('LEFT'); rows[i].title:SetWordWrap(false); rows[i].title:SetHeight(22); readableFont(rows[i].title,15)
        local goldColor = OldKraken.UIStyle.Colors and OldKraken.UIStyle.Colors.brandGold
        if goldColor then rows[i].title:SetTextColor(goldColor[1], goldColor[2], goldColor[3]) end
        rows[i].meta=rows[i]:CreateFontString(nil,'OVERLAY','GameFontHighlight'); rows[i].meta:SetPoint('TOPLEFT',rows[i],'TOPLEFT',68,-38); rows[i].meta:SetWidth(embedded and 230 or 200); rows[i].meta:SetJustifyH('LEFT'); rows[i].meta:SetWordWrap(false); rows[i].meta:SetHeight(20); readableFont(rows[i].meta,13)
        local mutedColor = OldKraken.UIStyle.Colors and OldKraken.UIStyle.Colors.mutedText
        if mutedColor then rows[i].meta:SetTextColor(mutedColor[1], mutedColor[2], mutedColor[3]) end
        rows[i].date=rows[i]:CreateFontString(nil,'OVERLAY','GameFontHighlightSmall'); rows[i].date:SetPoint('TOPRIGHT',rows[i],'TOPRIGHT',-12,-12); rows[i].date:SetWidth(98); rows[i].date:SetJustifyH('RIGHT'); rows[i].date:SetWordWrap(false); readableFont(rows[i].date,12)
        if mutedColor then rows[i].date:SetTextColor(mutedColor[1], mutedColor[2], mutedColor[3]) end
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

    local scroll=CreateFrame('ScrollFrame','OldKrakenEventsDetailsScroll',f,'UIPanelScrollFrameTemplate'); scroll:SetPoint('TOPLEFT',f,'TOPLEFT',450+shift,embedded and -117 or -103); scroll:SetSize(detailsWidth,embedded and 394 or 320)
    if OldKraken.UIStyle.ScrollBar then OldKraken.UIStyle.ScrollBar(scroll) end
    f.detailsContent=CreateFrame('Frame',nil,scroll); f.detailsContent:SetSize(detailsWidth,250); scroll:SetScrollChild(f.detailsContent); f.signupRows={}
    f.detailsTitle=f.detailsContent:CreateFontString(nil,'OVERLAY','GameFontNormalLarge'); f.detailsTitle:SetPoint('TOPLEFT'); f.detailsTitle:SetWidth(detailsWidth); f.detailsTitle:SetJustifyH('LEFT'); f.detailsTitle:SetWordWrap(true); f.detailsTitle:SetTextColor(0.88, 0.69, 0.32, 1); readableFont(f.detailsTitle,18)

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
    local function roleButton(column,role)
        local button=CreateFrame('Button',nil,f.detailsContent)
        button:SetPoint('TOPLEFT',column,'TOPLEFT',0,0)
        button:SetHighlightTexture('Interface\\QuestFrame\\UI-QuestTitleHighlight')
        button:SetScript('OnClick',function()
            f.roleFilter=f.roleFilter~=role and role or false
            scroll:SetVerticalScroll(0); refresh()
        end)
        button:SetScript('OnEnter',function(self)
            if GameTooltip then GameTooltip:SetOwner(self,'ANCHOR_RIGHT'); GameTooltip:SetText(T('Фільтр: ')..roles[role]); GameTooltip:AddLine(T('Повторний клік — показати всіх'),1,1,1); GameTooltip:Show() end
        end)
        button:SetScript('OnLeave',function() if GameTooltip then GameTooltip:Hide() end end)
        return button
    end
    for i=1,3 do
        local column=f.detailsContent:CreateFontString(nil,'OVERLAY','GameFontHighlight')
        column:SetWidth(math.floor(detailsWidth/3)-4); column:SetJustifyH('LEFT'); column:SetWordWrap(true); column:SetSpacing(6); readableFont(column,13)
        f.roleColumns[i]=column
        f.roleButtons[i]=roleButton(column,({'tank','healer','dps'})[i])
    end
    f.roleFlex=f.detailsContent:CreateFontString(nil,'OVERLAY','GameFontHighlight'); f.roleFlex:SetWidth(detailsWidth); f.roleFlex:SetJustifyH('LEFT'); readableFont(f.roleFlex,13)
    f.flexButton=roleButton(f.roleFlex,'flex'); f.flexButton:SetWidth(detailsWidth)
    f.participantHeader=f.detailsContent:CreateFontString(nil,'OVERLAY','GameFontNormal'); f.participantHeader:SetWidth(detailsWidth); f.participantHeader:SetJustifyH('LEFT'); f.participantHeader:SetTextColor(0.88, 0.69, 0.32, 1); readableFont(f.participantHeader,15)
    f.details=f.detailsContent:CreateFontString(nil,'OVERLAY','GameFontHighlight'); f.details:SetPoint('TOPLEFT',f.detailsContent,'TOPLEFT',0,0); f.details:SetWidth(detailsWidth); f.details:SetJustifyH('LEFT'); f.details:SetJustifyV('TOP'); f.details:SetWordWrap(true); f.details:SetSpacing(4); readableFont(f.details,15)
    f.roleSelector=createRoleSelector(f,450+shift,embedded and -562 or -395,134)
    f.join=action(f,T('Записатися'),450+shift+140,embedded and -562 or -395,116,function() if selected and currentRole~='' and not Events:Signup(selected,currentRole) then chatError(T('Old Kraken: не вдалося записатися; перевірте місця та зв’язок.')) end end,'primary',{rounded=true,height=34})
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
    local hour,minute=0,0
    local getDate, setDate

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
    f.step2 = createStepHeader(2, T('Оберіть рейд'), -191)
    f.step3 = createStepHeader(3, T('Деталі'), -321)

    -- Step 3 fields: Назва, Дата, Час (hour : minute), Місць stepper (2-40), Опис
    local titleCaption = f:CreateFontString(nil, 'OVERLAY', 'GameFontNormalSmall')
    titleCaption:SetPoint('TOPLEFT', f, 'TOPLEFT', 0, -359)
    titleCaption:SetText(T('Назва · заповнюється автоматично'))
    if muted then titleCaption:SetTextColor(muted[1], muted[2], muted[3]) end
    f.title = CreateFrame('EditBox', nil, f, 'InputBoxTemplate')
    OldKraken.UIStyle.Input(f.title)
    f.title:SetPoint('TOPLEFT', f, 'TOPLEFT', 0, -380); f.title:SetSize(414, 34)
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
        local dateStr = day and string.format('%02d.%02d.%04d %02d:%02d', day.day, day.month, day.year, hour, minute) or string.format(T('дату не вибрано %02d:%02d'), hour, minute)
        local sizeNum = math.max(2, math.min(40, tonumber(self.size:GetText()) or 10))
        self.summaryLine:SetText(string.format(T('%s · %s · %s · %d місць'), kindName, titleText, dateStr, sizeNum))
    end

    f.title:SetScript('OnTextChanged', function(self)
        if not settingAutoTitle then
            local value = self:GetText() or ''
            manualTitle = f.creationMode and value ~= '' and value ~= autoFilledTitle or false
        end
        f:UpdateSummary()
    end)

    getDate, setDate = datePicker(f, function() f:UpdateSummary() end)
    f.SetDate = setDate

    local hourValues,hourLabels={},{}
    for value=0,23 do hourValues[#hourValues+1]=value; hourLabels[value]=string.format('%02d',value) end
    local timeLabel=f:CreateFontString(nil,'OVERLAY','GameFontNormalSmall')
    timeLabel:SetPoint('TOPLEFT',f,'TOPLEFT',588,-359); timeLabel:SetText(T('Час'))
    if muted then timeLabel:SetTextColor(muted[1],muted[2],muted[3]) end
    local minuteLabel=f:CreateFontString(nil,'OVERLAY','GameFontNormalSmall')
    minuteLabel:SetPoint('TOPLEFT',f,'TOPLEFT',668,-390); minuteLabel:SetText(':')
    f.hourMenu=selectMenu(f,'OldKrakenEventsHour',588,-380,82,hourValues,hourLabels,function() return hour end,function(v) hour=v; f:UpdateSummary() end)
    f.minuteMenu=selectMinutes(f,680,-380,function() return minute end,function(v) minute=v; f:UpdateSummary() end)

    -- Місць stepper (2-40)
    local sizeCaption = f:CreateFontString(nil, 'OVERLAY', 'GameFontNormalSmall')
    sizeCaption:SetPoint('TOPLEFT', f, 'TOPLEFT', 770, -359); sizeCaption:SetText(T('Місць · 2–40'))
    if muted then sizeCaption:SetTextColor(muted[1], muted[2], muted[3]) end
    f.size = CreateFrame('EditBox', nil, f, 'InputBoxTemplate')
    OldKraken.UIStyle.Input(f.size)
    f.size:SetPoint('TOPLEFT', f, 'TOPLEFT', 806, -380); f.size:SetSize(58, 34)
    f.size:SetAutoFocus(false); f.size:SetJustifyH('CENTER'); f.size:SetText('10')
    f.size.label = sizeCaption
    f.size:SetScript('OnEscapePressed', function(self) self:ClearFocus() end)
    f.size:SetScript('OnTextChanged', function() f:UpdateSummary() end)
    local function stepSize(delta)
        local current = tonumber(f.size:GetText()) or 10
        local nextVal = math.max(2, math.min(40, current + delta))
        f.size:SetText(tostring(nextVal))
        f:UpdateSummary()
    end
    f.sizeMinus = action(f, '-', 770, -380, 34, function() stepSize(-1) end, nil, {rounded = true, height = 34})
    f.sizePlus = action(f, '+', 866, -380, 34, function() stepSize(1) end, nil, {rounded = true, height = 34})

    -- Row 2: Опис (full width 900)
    local descCaption = f:CreateFontString(nil, 'OVERLAY', 'GameFontNormalSmall')
    descCaption:SetPoint('TOPLEFT', f, 'TOPLEFT', 0, -430); descCaption:SetText(T('Опис · необов’язково'))
    if muted then descCaption:SetTextColor(muted[1], muted[2], muted[3]) end
    f.description = CreateFrame('EditBox', nil, f, 'InputBoxTemplate')
    OldKraken.UIStyle.Input(f.description)
    f.description:SetPoint('TOPLEFT', f, 'TOPLEFT', 0, -451); f.description:SetSize(900, 34)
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

    -- Step 2: Location cards + 'Без конкретної локації' button
    local activityButton = f:CreateFontString(nil, 'OVERLAY', 'GameFontHighlightSmall')
    activityButton:SetPoint('TOPLEFT', f, 'TOPLEFT', 210, -196); activityButton:SetSize(280, 20); activityButton:SetJustifyH('LEFT')
    f.activityButton = activityButton

    local function chooseActivity(value)
        activity = value
        syncAutoTitle()
        activityButton:SetText(value ~= '' and activityLabels[value] or T('Без конкретної локації'))
        if f.noLocationButton and f.noLocationButton.SetActive then
            f.noLocationButton:SetActive(value == '')
        end
        if catalog[currentKind] then f:ShowActivityCards() end
        f:UpdateSummary()
    end

    if OldKraken.UIStyle.Chip then
        f.noLocationButton = OldKraken.UIStyle.Chip(f, T('Без конкретної локації'), {width = 182, height = 34, center = true, active = true, selStyle = true})
        f.noLocationButton:SetPoint('TOPLEFT', f, 'TOPLEFT', 718, -187)
        f.noLocationButton:SetScript('OnClick', function() chooseActivity('') end)
    else
        f.noLocationButton = action(f, T('Без конкретної локації'), 718, -187, 182, function() chooseActivity('') end)
        f.noLocationButton:SetHeight(34)
    end

    local grid = CreateFrame('Frame', nil, f)
    grid:SetSize(900, 74); grid:SetPoint('TOPLEFT', f, 'TOPLEFT', 0, -232)
    grid:SetFrameLevel(f:GetFrameLevel() + 5); grid:EnableMouse(true); grid:EnableMouseWheel(true)
    grid.heading = f.step2.title
    local clip = CreateFrame('Frame', nil, grid); clip:SetPoint('TOPLEFT', grid, 'TOPLEFT', 0, 0); clip:SetSize(900, 70)
    if clip.SetClipsChildren then pcall(clip.SetClipsChildren, clip, true) end
    local body = CreateFrame('Frame', nil, clip); body:SetSize(900, 1)
    grid.cards = {}; grid.offset = 0; grid.full = 1
    function grid:ScrollTo(value)
        self.offset = math.max(0, math.min(math.max(0, self.full - 70), value))
        body:ClearAllPoints(); body:SetPoint('TOPLEFT', clip, 'TOPLEFT', 0, self.offset)
    end
    local function wheel(_, delta)
        if OldKraken.UIHub and OldKraken.UIHub.HandleScaleWheel and OldKraken.UIHub:HandleScaleWheel(delta) then return end
        grid:ScrollTo(grid.offset - delta * 70)
    end
    grid:SetScript('OnMouseWheel', wheel); clip:EnableMouseWheel(true); clip:SetScript('OnMouseWheel', wheel)
    f.activityCards = grid
    function f:ShowActivityCards()
        f.step2:SetTitle(currentKind == 'raid' and T('Оберіть рейд') or (currentKind == 'dungeon' and T('Оберіть підземелля') or T('Локація')))
        local width = 292
        local level = type(UnitLevel) == 'function' and tonumber((UnitLevel('player'))) or 0; level = level or 0
        local count = 0
        local gold = OldKraken.UIStyle.Colors and OldKraken.UIStyle.Colors.brandGold
        for _, entry in ipairs(catalog[currentKind] or {}) do
            if entry.value ~= '' then
                count = count + 1
                local card = grid.cards[count]
                if not card then
                    card = CreateFrame('Button', nil, body); OldKraken.UIStyle.Button(card)
                    card:SetSize(width, 64); card:SetPoint('TOPLEFT', body, 'TOPLEFT', ((count - 1) % 3) * (width + 12), -math.floor((count - 1) / 3) * 70)
                    card.art = card:CreateTexture(nil, 'ARTWORK'); card.art:SetSize(44, 44); card.art:SetPoint('TOPLEFT', card, 'TOPLEFT', 11, -10)
                    card.title = card:CreateFontString(nil, 'OVERLAY', 'GameFontNormal'); card.title:SetPoint('TOPLEFT', card, 'TOPLEFT', 67, -13); card.title:SetSize(width - 75, 20); card.title:SetJustifyH('LEFT'); card.title:SetWordWrap(false)
                    if gold then card.title:SetTextColor(gold[1], gold[2], gold[3]) end
                    card.levels = card:CreateFontString(nil, 'OVERLAY', 'GameFontHighlightSmall'); card.levels:SetPoint('TOPLEFT', card, 'TOPLEFT', 67, -34); card.levels:SetWidth(width - 75); card.levels:SetJustifyH('LEFT')
                    if muted then card.levels:SetTextColor(muted[1], muted[2], muted[3]) end
                    card:SetScript('OnClick', function(self) if self.entry then chooseActivity(self.entry.value) end end)
                    card:EnableMouseWheel(true); card:SetScript('OnMouseWheel', wheel)
                    grid.cards[count] = card
                end
                card.entry = entry
                local fits = level == 0 or (level >= entry.min - 2 and level <= entry.max + 2)
                catalog.SetArtwork(card.art, entry.value); card.art:SetDesaturated(not fits); card.art:SetAlpha(fits and 1 or 0.55)
                card.title:SetText(entry.label)
                card.levels:SetText(T('рівень ') .. (entry.min == entry.max and tostring(entry.min) or (entry.min .. '–' .. entry.max)) .. (fits and T('  |cff69dc8cпід ваш рівень|r') or ''))
                if OldKraken.UIStyle.ApplySelection then OldKraken.UIStyle.ApplySelection(card, entry.value == activity) end
                card:UnlockHighlight()
                card:Show()
            end
        end
        for i = count + 1, #grid.cards do grid.cards[i]:Hide(); grid.cards[i].entry = nil end
        grid.full = math.max(1, math.ceil(count / 3) * 70); body:SetHeight(grid.full)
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
    local function showActivity()
        local enabled = catalog[currentKind] ~= nil
        for key, chip in pairs(f.kindChips) do
            if chip.SetActive then chip:SetActive(key == currentKind) end
        end
        f.step2:SetTitle(currentKind == 'raid' and T('Оберіть рейд') or (currentKind == 'dungeon' and T('Оберіть підземелля') or T('Локація')))
        activityButton:SetShown(f.creationMode)
        activityButton:SetText(activity ~= '' and activityLabels[activity] or T('Без конкретної локації'))
        if f.noLocationButton and f.noLocationButton.SetActive then f.noLocationButton:SetActive(activity == '') end
        if f.creationMode and enabled then f:ShowActivityCards() else grid:Hide() end
        f:UpdateSummary()
    end
    local chipX = 0
    for _, item in ipairs(chipOrder) do
        local kindKey = item.key
        local chip
        if OldKraken.UIStyle.Chip then
            chip = OldKraken.UIStyle.Chip(f, item.label, {width = item.width, height = 34, center = true, active = (kindKey == currentKind), selStyle = true})
            chip:SetPoint('TOPLEFT', f, 'TOPLEFT', chipX, -138)
        else
            chip = action(f, item.label, chipX, -138, item.width, function() end)
            chip:SetHeight(34)
            function chip:SetActive(a) self.active = a and true or false end
        end
        chip:SetScript('OnClick', function()
            currentKind = kindKey
            activity = ''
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
        if f.title then
            if f.title.SetEnabled then f.title:SetEnabled(flag) end
            if f.title.EnableMouse then f.title:EnableMouse(flag) end
        end
        if f.size then
            if f.size.SetEnabled then f.size:SetEnabled(flag) end
            if f.size.EnableMouse then f.size:EnableMouse(flag) end
        end
        for _, btn in ipairs({f.dateButton, f.sizeMinus, f.sizePlus, f.noLocationButton}) do
            if btn and btn.SetEnabled then btn:SetEnabled(flag) end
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
        autoFilledTitle = nil
        manualTitle = false
        settingAutoTitle = true
        f.title:SetText('')
        settingAutoTitle = false
        f.description:SetText('')
        if f.descriptionHint then f.descriptionHint:SetShown(false) end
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
        populateFormFromEvent(e)
        setNonDescControlsEnabled(true)
        if f.submit then f.submit:SetText(T('Зберегти зміни')) end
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
        populateFormFromEvent(e)
        if f.submit then f.submit:SetText(T('Зберегти опис')) end
        f.creationMode = true
        showActivity()
        setNonDescControlsEnabled(false)
        refresh()
        setNonDescControlsEnabled(false)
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
        if Events:Create(f.title:GetText(), f.description:GetText(), when, currentKind, f.size:GetText(), activity) then
            if f.announceGuildEnabled and type(IsInGuild) == 'function' and IsInGuild() then
                local sent, err = sendGuildAnnouncement(eventTitle, when, f.size:GetText())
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
        f.noLocationButton, activityButton,
        f.title, f.title.label, f.dateButton, f.dateCaption,
        timeLabel, minuteLabel, f.hourMenu, f.minuteMenu,
        f.size, f.size.label, f.sizeMinus, f.sizePlus,
        f.description, f.description.label,
        f.summaryBar, f.cancelCreate, f.submit,
    }
    f.viewControls={f.empty,f.emptyAction,f.previousPage,f.nextPage,f.pageLabel,scroll,f.join,f.leave,f.cancel,f.reannounce,f.inviteAll,f.edit,f.editDesc,f.assistantsBtn,f.roleSelector,f.detailPanel}
    f.SetCreationMode=function(_,value) if f.ResetDraft then f:ResetDraft() end; f.creationMode=value==true; refresh() end
    f:HookScript('OnShow', function()
        refresh()
        requestSyncOnOpen()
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

function Events:ShowEvent(key)
    if window then window.creationMode=false end
    if events[key] and not events[key].cancelled then selected=key end
    self:Show()
end
if OldKraken.UIHub then
    OldKraken.UIHub:RegisterPage('events', 'Івенти', '04', function(parent)
        if not active then connect() end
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
