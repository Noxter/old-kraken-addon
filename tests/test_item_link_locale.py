from pathlib import Path

from lupa.lua51 import LuaRuntime


ROOT = Path(__file__).resolve().parents[1]
SOURCE = (ROOT / 'ItemLinkLocale.lua').read_text(encoding='utf-8')
DATABASE_SRC = (ROOT / 'Database.lua').read_text(encoding='utf-8')
LOCALE_SRC = (ROOT / 'Locale.lua').read_text(encoding='utf-8')


def make_client(extra_setup=''):
    lua = LuaRuntime(unpack_returned_tuples=True)
    lua.execute(
        '''
        registered = {}
        registerCounts = {}
        getInfoCalls = 0
        getInfoArgs = {}
        requestCalls = 0
        requestedIds = {}
        itemNames = {}
        itemLinks = {}
        secretValues = {}
        inaccessibleValues = {}
        eventHandler = nil
        nowTime = 100

        function GetTime()
            return nowTime
        end

        OldKraken = {
            DB = {
                settings = {
                    localizeItemLinks = true,
                },
            },
        }

        function issecretvalue(v)
            return secretValues[v] == true
        end

        function canaccessvalue(v)
            return not inaccessibleValues[v]
        end

        C_Item = {
            GetItemInfo = function(arg)
                getInfoCalls = getInfoCalls + 1
                getInfoArgs[#getInfoArgs + 1] = arg
                if itemLinks[arg] ~= nil then
                    return itemNames[arg], itemLinks[arg]
                end
                if itemNames[arg] ~= nil then
                    return itemNames[arg]
                end
                if type(arg) == 'string' then
                    local idStr = arg:match('^item:(%d+):')
                    local id = idStr and tonumber(idStr)
                    if id then
                        if itemLinks[id] ~= nil then
                            return itemNames[id], itemLinks[id]
                        end
                        return itemNames[id]
                    end
                end
                return nil
            end,
            RequestLoadItemDataByID = function(id)
                requestCalls = requestCalls + 1
                requestedIds[#requestedIds + 1] = id
            end,
        }

        ChatFrameUtil = {
            AddMessageEventFilter = function(event, fn)
                registered[event] = fn
                registerCounts[event] = (registerCounts[event] or 0) + 1
            end,
        }

        function CreateFrame()
            return {
                RegisterEvent = function() end,
                SetScript = function(_, script, fn)
                    if script == 'OnEvent' then
                        eventHandler = fn
                    end
                end,
            }
        end
        '''
        + extra_setup
    )
    lua.execute(SOURCE)
    return lua


# 1, 2, 3, 4: Name replacement preserving payload, color codes, multiple links, dedup, early exit, CHAT_MSG_LOOT
lua = make_client()
lua.execute(
    '''
    itemNames[19019] = 'Громовержець, Благословенний клинок Шукача Вітру'
    itemNames[17182] = 'Сульфурас, Рука Раґнароса'

    local filter = registered['CHAT_MSG_GUILD']
    assert(type(filter) == 'function')
    assert(registered['CHAT_MSG_WHISPER'] == filter)
    assert(registered['CHAT_MSG_RAID'] == filter)
    assert(registered['CHAT_MSG_LOOT'] == filter)

    -- 1 & 2: Color codes and payload preserved, GetItemInfo receives full payload
    local msg1 = 'Поглянь на |cffff8000|Hitem:19019:0:0:0:0:0:0:0|h[Thunderfury, Blessed Blade of the Windseeker]|h|r!'
    local hide, out, sender, lang, chan, flag = filter(nil, 'CHAT_MSG_GUILD', msg1, 'Alice', 'Ukrainian', nil, 42)
    assert(hide == false)
    assert(out == 'Поглянь на |cffff8000|Hitem:19019:0:0:0:0:0:0:0|h[Громовержець, Благословенний клинок Шукача Вітру]|h|r!')
    assert(sender == 'Alice' and lang == 'Ukrainian' and chan == nil and flag == 42)
    assert(getInfoCalls == 1 and getInfoArgs[1] == 'item:19019:0:0:0:0:0:0:0')

    -- CHAT_MSG_LOOT works as well
    local hideLoot, outLoot = filter(nil, 'CHAT_MSG_LOOT', 'Ви отримуєте здобич: |cffff8000|Hitem:19019:0:0:0:0:0:0:0|h[Thunderfury]|h|r.')
    assert(hideLoot == false)
    assert(outLoot == 'Ви отримуєте здобич: |cffff8000|Hitem:19019:0:0:0:0:0:0:0|h[Громовержець, Благословенний клинок Шукача Вітру]|h|r.')

    -- 3: Multiple item links + duplicate link in same message
    getInfoCalls = 0
    local msg2 = '|cffff8000|Hitem:19019:0:0:0:0:0:0:0|h[Thunderfury]|h|r та |cffff8000|Hitem:17182:0:0:0:0:0:0:0|h[Sulfuras]|h|r і ще |cffff8000|Hitem:19019:0:0:0:0:0:0:0|h[Thunderfury]|h|r'
    local hide2, out2 = filter(nil, 'CHAT_MSG_GUILD', msg2, 'Bob')
    assert(hide2 == false)
    assert(out2 == '|cffff8000|Hitem:19019:0:0:0:0:0:0:0|h[Громовержець, Благословенний клинок Шукача Вітру]|h|r та |cffff8000|Hitem:17182:0:0:0:0:0:0:0|h[Сульфурас, Рука Раґнароса]|h|r і ще |cffff8000|Hitem:19019:0:0:0:0:0:0:0|h[Громовержець, Благословенний клинок Шукача Вітру]|h|r')
    assert(getInfoCalls == 1)

    -- Modern sparse payload with >= 7 colons (empty optional fields) has its own cache entry
    getInfoCalls = 0
    local hideSparse, outSparse = filter(nil, 'CHAT_MSG_GUILD', '|cffff8000|Hitem:19019::::::::60:::::|h[Thunderfury]|h|r')
    assert(hideSparse == false and outSparse == '|cffff8000|Hitem:19019::::::::60:::::|h[Громовержець, Благословенний клинок Шукача Вітру]|h|r')
    assert(getInfoCalls == 1)
    filter(nil, 'CHAT_MSG_GUILD', '|cffff8000|Hitem:19019::::::::60:::::|h[Thunderfury]|h|r')
    assert(getInfoCalls == 1)

    -- Modern payload with trailing Player GUID (WoW Forever 1.60.1)
    itemNames[252483] = 'Dämmerrüstung'
    local hideGuid, outGuid = filter(nil, 'CHAT_MSG_GUILD', '|cnIQ4:|Hitem:252483::::::::60:1485::::::::Player-6945-00C32D57:|h[Dawn Armor]|h|r')
    assert(hideGuid == false and outGuid == '|cnIQ4:|Hitem:252483::::::::60:1485::::::::Player-6945-00C32D57:|h[Dämmerrüstung]|h|r')

    -- 4: Early-exit when no |Hitem: is present (0 API calls)
    getInfoCalls = 0
    requestCalls = 0
    local nret = select('#', filter(nil, 'CHAT_MSG_GUILD', 'Звичайний текст без предметів |Hspell:1234|h[Spell]|h', 'Bob'))
    assert(nret == 1)
    assert(filter(nil, 'CHAT_MSG_GUILD', 'Звичайний текст', 'Bob') == false)
    assert(getInfoCalls == 0 and requestCalls == 0)
    '''
)


# 5, 6, 7, 8: Uncached passthrough, RequestLoadItemDataByID dedup, next message cached, no negative cache
lua = make_client()
lua.execute(
    '''
    local filter = registered['CHAT_MSG_SAY']
    local msg = 'Випав |cff0070dd|Hitem:12345:0:0:0:0:0:0:0|h[Blue Sword]|h|r!'

    -- 5: Uncached item is NOT hidden or delayed
    local nret = select('#', filter(nil, 'CHAT_MSG_SAY', msg, 'Bob'))
    local h = filter(nil, 'CHAT_MSG_SAY', msg, 'Bob')
    assert(nret == 1 and h == false)

    -- 6: RequestLoadItemDataByID deduplicated across repeated messages
    assert(requestCalls == 1 and requestedIds[1] == 12345)

    -- 8: Failed load does NOT negatively cache; item can still resolve later
    eventHandler(nil, 'GET_ITEM_INFO_RECEIVED', 12345, false)
    itemNames[12345] = 'Синій меч'

    -- 7: Next message resolves and caches
    local h2, out2 = filter(nil, 'CHAT_MSG_SAY', msg, 'Bob')
    assert(h2 == false)
    assert(out2 == 'Випав |cff0070dd|Hitem:12345:0:0:0:0:0:0:0|h[Синій меч]|h|r!')

    -- Subsequent message uses cache (0 extra GetItemInfo calls)
    getInfoCalls = 0
    local h3, out3 = filter(nil, 'CHAT_MSG_SAY', msg, 'Bob')
    assert(h3 == false and out3 == out2 and getInfoCalls == 0)
    '''
)


# 9: MAX_CACHE = 1024 FIFO eviction + queue compaction over long session
lua = make_client()
lua.execute(
    '''
    local filter = registered['CHAT_MSG_GUILD']
    for i = 1, 1024 do
        itemNames[i] = 'Предмет_' .. i
        local _, out = filter(nil, 'CHAT_MSG_GUILD', '|Hitem:' .. i .. ':0:0:0:0:0:0:0|h[Item_' .. i .. ']|h')
        assert(out == '|Hitem:' .. i .. ':0:0:0:0:0:0:0|h[Предмет_' .. i .. ']|h')
    end

    -- Item 1 and Item 2 are currently in cache
    getInfoCalls = 0
    filter(nil, 'CHAT_MSG_GUILD', '|Hitem:1:0:0:0:0:0:0:0|h[Item_1]|h')
    filter(nil, 'CHAT_MSG_GUILD', '|Hitem:2:0:0:0:0:0:0:0|h[Item_2]|h')
    assert(getInfoCalls == 0)

    -- Insert 1025th item -> evicts Item 1 (oldest)
    itemNames[1025] = 'Предмет_1025'
    filter(nil, 'CHAT_MSG_GUILD', '|Hitem:1025:0:0:0:0:0:0:0|h[Item_1025]|h')

    -- Item 2 is still cached
    getInfoCalls = 0
    filter(nil, 'CHAT_MSG_GUILD', '|Hitem:2:0:0:0:0:0:0:0|h[Item_2]|h')
    assert(getInfoCalls == 0)

    -- Item 1 was evicted, so GetItemInfo is called again
    filter(nil, 'CHAT_MSG_GUILD', '|Hitem:1:0:0:0:0:0:0:0|h[Item_1]|h')
    assert(getInfoCalls == 1)
    '''
)


# 10: MAX_PENDING = 200 cap, event release, API error cleanup, and TTL expiration
lua = make_client()
lua.execute(
    '''
    local filter = registered['CHAT_MSG_GUILD']
    for i = 1, 205 do
        filter(nil, 'CHAT_MSG_GUILD', '|Hitem:' .. (50000 + i) .. ':0:0:0:0:0:0:0|h[U]|h')
    end
    assert(requestCalls == 200)

    -- Completing one frees a pending slot
    eventHandler(nil, 'ITEM_DATA_LOAD_RESULT', 50001, true)
    filter(nil, 'CHAT_MSG_GUILD', '|Hitem:60001:0:0:0:0:0:0:0|h[U]|h')
    assert(requestCalls == 201)

    -- Stale pending entries expire after PENDING_TTL (30s) without timers/OnUpdate
    nowTime = 131
    filter(nil, 'CHAT_MSG_GUILD', '|Hitem:60002:0:0:0:0:0:0:0|h[U]|h')
    assert(requestCalls == 202)

    -- Previously stale ID can be requested again after TTL
    filter(nil, 'CHAT_MSG_GUILD', '|Hitem:50002:0:0:0:0:0:0:0|h[U]|h')
    assert(requestCalls == 203)
    '''
)

lua_rerequest = make_client()
lua_rerequest.execute(
    '''
    local filter = registered['CHAT_MSG_GUILD']
    -- 1. Request ID 123 at t=100, then ID 456 at t=105
    nowTime = 100
    filter(nil, 'CHAT_MSG_GUILD', '|Hitem:123:0:0:0:0:0:0:0|h[A]|h')
    nowTime = 105
    filter(nil, 'CHAT_MSG_GUILD', '|Hitem:456:0:0:0:0:0:0:0|h[B]|h')
    assert(requestCalls == 2)

    -- 2. Complete ID 123 and re-request ID 123 at t=120
    eventHandler(nil, 'GET_ITEM_INFO_RECEIVED', 123, true)
    nowTime = 120
    filter(nil, 'CHAT_MSG_GUILD', '|Hitem:123:0:0:0:0:0:0:0|h[A]|h')
    assert(requestCalls == 3)

    -- 3. At t=136: old queue entry 123@100 is skipped without blocking 456@105 (expired)
    -- and without falsely clearing active 123@120
    nowTime = 136
    filter(nil, 'CHAT_MSG_GUILD', '|Hitem:456:0:0:0:0:0:0:0|h[B]|h')
    assert(requestCalls == 4) -- 456 expired and was re-requested

    filter(nil, 'CHAT_MSG_GUILD', '|Hitem:123:0:0:0:0:0:0:0|h[A]|h')
    assert(requestCalls == 4) -- 123@120 is still pending, NOT re-requested
    '''
)

lua_same_tick = make_client()
lua_same_tick.execute(
    '''
    local filter = registered['CHAT_MSG_GUILD']
    -- 1. Request ID 123 at t=100, complete it, and re-request ID 123 in the SAME GetTime() tick (t=100)
    nowTime = 100
    filter(nil, 'CHAT_MSG_GUILD', '|Hitem:123:0:0:0:0:0:0:0|h[A]|h')
    eventHandler(nil, 'GET_ITEM_INFO_RECEIVED', 123, true)
    filter(nil, 'CHAT_MSG_GUILD', '|Hitem:123:0:0:0:0:0:0:0|h[A]|h')
    assert(requestCalls == 2)

    -- 2. Fill remaining 199 pending slots at t=105 (total active = 200)
    nowTime = 105
    for i = 1, 199 do
        filter(nil, 'CHAT_MSG_GUILD', '|Hitem:' .. (80000 + i) .. ':0:0:0:0:0:0:0|h[X]|h')
    end
    assert(requestCalls == 201)

    -- 3. At t=130: stale seq=1 (123@100) is skipped without decrementing pendingCount,
    -- while active seq=2 (123@100) expires -> exactly 1 slot freed (199 active)
    nowTime = 130
    filter(nil, 'CHAT_MSG_GUILD', '|Hitem:90001:0:0:0:0:0:0:0|h[Y]|h')
    assert(requestCalls == 202) -- 1 slot was freed

    -- Next request must be blocked because active count is back at 200 (no double-decrement)
    filter(nil, 'CHAT_MSG_GUILD', '|Hitem:90002:0:0:0:0:0:0:0|h[Z]|h')
    assert(requestCalls == 202)
    '''
)

lua_req_err = make_client(
    '''
    failNextRequest = true
    C_Item.RequestLoadItemDataByID = function(id)
        requestCalls = requestCalls + 1
        if failNextRequest then
            error('load failed')
        end
        requestedIds[#requestedIds + 1] = id
    end
    '''
)
lua_req_err.execute(
    '''
    local filter = registered['CHAT_MSG_GUILD']
    -- First attempt errors inside pcall -> slot must NOT stay occupied
    filter(nil, 'CHAT_MSG_GUILD', '|Hitem:70001:0:0:0:0:0:0:0|h[Err]|h')
    assert(requestCalls == 1)

    -- Second attempt succeeds for the same ID because the failed slot was freed
    failNextRequest = false
    filter(nil, 'CHAT_MSG_GUILD', '|Hitem:70001:0:0:0:0:0:0:0|h[Err]|h')
    assert(requestCalls == 2 and requestedIds[1] == 70001)
    '''
)


# 11: issecretvalue / canaccessvalue guards
lua = make_client()
lua.execute(
    '''
    local filter = registered['CHAT_MSG_GUILD']
    local secretMsg = '|Hitem:99:0:0:0:0:0:0:0|h[Secret]|h'
    secretValues[secretMsg] = true
    assert(select('#', filter(nil, 'CHAT_MSG_GUILD', secretMsg, 'Bob')) == 1)
    assert(getInfoCalls == 0)

    local inaccMsg = '|Hitem:100:0:0:0:0:0:0:0|h[Inacc]|h'
    inaccessibleValues[inaccMsg] = true
    assert(select('#', filter(nil, 'CHAT_MSG_GUILD', inaccMsg, 'Bob')) == 1)
    assert(getInfoCalls == 0)

    -- Secret return value from GetItemInfo is ignored safely
    local secretResult = 'SecretLocalized'
    secretValues[secretResult] = true
    itemNames[101] = secretResult
    assert(select('#', filter(nil, 'CHAT_MSG_GUILD', '|Hitem:101:0:0:0:0:0:0:0|h[Orig]|h', 'Bob')) == 1)
    '''
)


# 12: Disabled toggle (localizeItemLinks = false or nil DB) short-circuits
lua = make_client()
lua.execute(
    '''
    itemNames[777] = 'Локалізований'
    local filter = registered['CHAT_MSG_GUILD']
    OldKraken.DB.settings.localizeItemLinks = false
    assert(select('#', filter(nil, 'CHAT_MSG_GUILD', '|Hitem:777:0:0:0:0:0:0:0|h[Original]|h', 'Bob')) == 1)
    assert(getInfoCalls == 0 and requestCalls == 0)

    OldKraken.DB = nil
    assert(select('#', filter(nil, 'CHAT_MSG_GUILD', '|Hitem:777:0:0:0:0:0:0:0|h[Original]|h', 'Bob')) == 1)
    assert(getInfoCalls == 0 and requestCalls == 0)
    '''
)


# 13: Unavailable APIs & partial registration idempotency
lua_no_api = make_client(
    '''
    C_Item = nil
    GetItemInfo = nil
    ChatFrameUtil = nil
    ChatFrame_AddMessageEventFilter = nil
    '''
)
lua_no_api.execute(
    '''
    assert(OldKraken.ItemLinkLocale.LocalizeMessage(OldKraken.ItemLinkLocale, '|Hitem:123:0:0:0:0:0:0:0|h[Test]|h') == nil)
    assert(eventHandler ~= nil)
    eventHandler(nil, 'PLAYER_LOGIN')
    '''
)

lua_partial = make_client(
    '''
    ChatFrameUtil = {
        AddMessageEventFilter = function(event, fn)
            if event == 'CHAT_MSG_LOOT' then
                error('modern failed for loot')
            end
            registered[event] = fn
            registerCounts[event] = (registerCounts[event] or 0) + 1
        end,
    }
    function ChatFrame_AddMessageEventFilter(event, fn)
        registered[event] = fn
        registerCounts[event] = (registerCounts[event] or 0) + 1
    end
    '''
)
lua_partial.execute(
    '''
    -- Trigger PLAYER_LOGIN retry as well
    eventHandler(nil, 'PLAYER_LOGIN')
    assert(type(registered['CHAT_MSG_GUILD']) == 'function')
    assert(type(registered['CHAT_MSG_LOOT']) == 'function')
    assert(registerCounts['CHAT_MSG_GUILD'] == 1)
    assert(registerCounts['CHAT_MSG_LOOT'] == 1)
    '''
)


# 14: Malformed / incomplete payloads (including positive ID with closed brackets) untouched
lua = make_client()
lua.execute(
    '''
    itemNames[123] = 'Тест'
    local filter = registered['CHAT_MSG_GUILD']
    local malformed = {
        '|Hitem:|h[Bad]|h',
        '|Hitem:abc:0:0:0:0:0:0:0|h[Bad]|h',
        '|Hitem:0:0:0:0:0:0:0:0|h[Bad]|h',
        '|Hitem:-5:0:0:0:0:0:0:0|h[Bad]|h',
        '|Hitem:123|h[Bad]|h',
        '|Hitem:123:0:0|h[Bad]|h',
        '|Hitem:123:0:0:0:0:0:0|h[Bad]|h',
        '|Hitem:123:abc:0:0:0:0:0:0|h[Bad]|h',
        '|Hitem:123:0:0:0:0:0:0:0|h[Unclosed',
        '|Hspell:123|h[Spell]|h',
    }
    for _, msg in ipairs(malformed) do
        assert(select('#', filter(nil, 'CHAT_MSG_GUILD', msg, 'Bob')) == 1)
    end
    assert(getInfoCalls == 0 and requestCalls == 0)
    '''
)


# 15: Random suffix (f7 ~= 0), bonus IDs, cache isolation, itemLink fallback, fail-safe, and async resolution
lua = make_client()
lua.execute(
    '''
    itemNames[1520] = 'Шкіряні чоботи'
    itemNames['item:1520:0:0:0:0:0:12:0'] = 'Шкіряні чоботи мавпи'
    itemNames['item:1520:0:0:0:0:0:13:0'] = 'Шкіряні чоботи ведмедя'
    -- Suffix 14 has no name (1st return nil), falls back to valid 2nd return itemLink
    itemLinks['item:1520:0:0:0:0:0:14:0'] = '|cff1eff00|Hitem:1520:0:0:0:0:0:14:0|h[Шкіряні чоботи сови]|h|r'
    -- Suffix 15 simulates API returning only base name -> fail-safe must preserve original
    itemNames['item:1520:0:0:0:0:0:15:0'] = 'Шкіряні чоботи'
    -- Suffix 16 simulates API returning itemLink with stripped suffix (f7=0) -> fail-safe must preserve original
    itemNames['item:1520:0:0:0:0:0:16:0'] = 'Шкіряні чоботи'
    itemLinks['item:1520:0:0:0:0:0:16:0'] = '|cff1eff00|Hitem:1520:0:0:0:0:0:0:0|h[Шкіряні чоботи]|h|r'

    local filter = registered['CHAT_MSG_GUILD']

    -- Two different suffixes of same itemID do not collide in cache or within same message
    local msgVariants = 'Маю |cff1eff00|Hitem:1520:0:0:0:0:0:12:0|h[Leather Boots of the Monkey]|h|r та |cff1eff00|Hitem:1520:0:0:0:0:0:13:0|h[Leather Boots of the Bear]|h|r'
    local hVar, outVar = filter(nil, 'CHAT_MSG_GUILD', msgVariants, 'Bob')
    assert(hVar == false)
    assert(outVar == 'Маю |cff1eff00|Hitem:1520:0:0:0:0:0:12:0|h[Шкіряні чоботи мавпи]|h|r та |cff1eff00|Hitem:1520:0:0:0:0:0:13:0|h[Шкіряні чоботи ведмедя]|h|r')

    -- Cached per full payload (0 extra calls)
    getInfoCalls = 0
    local hVar2, outVar2 = filter(nil, 'CHAT_MSG_GUILD', msgVariants, 'Bob')
    assert(hVar2 == false and outVar2 == outVar and getInfoCalls == 0)

    -- 2nd return itemLink fallback works when 1st return name is nil
    local hLink, outLink = filter(nil, 'CHAT_MSG_GUILD', '|cff1eff00|Hitem:1520:0:0:0:0:0:14:0|h[Leather Boots of the Owl]|h|r', 'Bob')
    assert(hLink == false and outLink == '|cff1eff00|Hitem:1520:0:0:0:0:0:14:0|h[Шкіряні чоботи сови]|h|r')

    -- Fail-safe: base name matching GetItemInfo(id) must NOT overwrite suffix-bearing display text
    requestCalls = 0
    local nFail1 = select('#', filter(nil, 'CHAT_MSG_GUILD', '|cff1eff00|Hitem:1520:0:0:0:0:0:15:0|h[Leather Boots of the Tiger]|h|r', 'Bob'))
    assert(nFail1 == 1 and requestCalls == 0)

    -- Fail-safe: stripped suffix in returned itemLink must NOT overwrite suffix-bearing display text
    local nFail2 = select('#', filter(nil, 'CHAT_MSG_GUILD', '|cff1eff00|Hitem:1520:0:0:0:0:0:16:0|h[Leather Boots of the Whale]|h|r', 'Bob'))
    assert(nFail2 == 1 and requestCalls == 0)

    -- Fail-safe: same-language base prefix truncation (without GetItemInfo(id)) preserves original
    itemNames['item:1521:0:0:0:0:0:17:0'] = 'Leather Boots'
    local nFail3 = select('#', filter(nil, 'CHAT_MSG_GUILD', '|cff1eff00|Hitem:1521:0:0:0:0:0:17:0|h[Leather Boots of the Eagle]|h|r', 'Bob'))
    assert(nFail3 == 1 and requestCalls == 0)

    -- Bonus IDs and fields after 8th are preserved and not collided
    itemNames['item:18803::::::::60::::2:4800:5001'] = 'Могутній жезл (Героїчний)'
    itemNames['item:18803::::::::60::::1:4800'] = 'Могутній жезл'
    local hB1, outB1 = filter(nil, 'CHAT_MSG_GUILD', "|cffa335ee|Hitem:18803::::::::60::::1:4800|h[Finkle's Lava Dredger]|h|r")
    local hB2, outB2 = filter(nil, 'CHAT_MSG_GUILD', "|cffa335ee|Hitem:18803::::::::60::::2:4800:5001|h[Finkle's Lava Dredger Heroic]|h|r")
    assert(hB1 == false and outB1 == '|cffa335ee|Hitem:18803::::::::60::::1:4800|h[Могутній жезл]|h|r')
    assert(hB2 == false and outB2 == '|cffa335ee|Hitem:18803::::::::60::::2:4800:5001|h[Могутній жезл (Героїчний)]|h|r')
    '''
)

# 15b: Async resolution of multiple variants sharing the same itemID (TransformMessages & Chattynator)
lua_async_variants = make_client(
    '''
    NUM_CHAT_WINDOWS = 1
    scheduledTimers = {}
    C_Timer = {
        After = function(delay, fn)
            scheduledTimers[#scheduledTimers + 1] = { delay = delay, fn = fn }
        end,
    }
    ChatFrame1 = {
        entries = {
            { message = 'Варіант 1: |cff1eff00|Hitem:1520:0:0:0:0:0:12:0|h[Leather Boots of the Monkey]|h|r' },
            { message = 'Варіант 2: |cff1eff00|Hitem:1520:0:0:0:0:0:13:0|h[Leather Boots of the Bear]|h|r' },
        },
        TransformMessages = function(self, pred, xform)
            for _, entry in ipairs(self.entries) do
                if pred(entry) then xform(entry) end
            end
        end,
    }
    '''
)
lua_async_variants.execute(
    '''
    local filter = registered['CHAT_MSG_GUILD']
    filter(nil, 'CHAT_MSG_GUILD', ChatFrame1.entries[1].message, 'Bob')
    filter(nil, 'CHAT_MSG_GUILD', ChatFrame1.entries[2].message, 'Bob')
    -- Numeric itemID load is deduplicated to 1 RequestLoadItemDataByID call
    assert(requestCalls == 1 and requestedIds[1] == 1520)

    -- Only suffix 12 resolves; suffix 13 returns base name (fail-safe)
    itemNames[1520] = 'Шкіряні чоботи'
    itemNames['item:1520:0:0:0:0:0:12:0'] = 'Шкіряні чоботи мавпи'
    itemNames['item:1520:0:0:0:0:0:13:0'] = 'Шкіряні чоботи'
    eventHandler(nil, 'GET_ITEM_INFO_RECEIVED', 1520, true)
    assert(#scheduledTimers == 1)
    scheduledTimers[1].fn()
    assert(ChatFrame1.entries[1].message == 'Варіант 1: |cff1eff00|Hitem:1520:0:0:0:0:0:12:0|h[Шкіряні чоботи мавпи]|h|r')
    assert(ChatFrame1.entries[2].message == 'Варіант 2: |cff1eff00|Hitem:1520:0:0:0:0:0:13:0|h[Leather Boots of the Bear]|h|r')
    '''
)


# 16: Database default & Locale integration
lua_db = LuaRuntime(unpack_returned_tuples=True)
lua_db.execute(
    '''
    OldKraken = { version = '0.5.9-alpha.1' }
    OldKrakenDB = nil
    function GetRealmName() return 'Forever' end
    function GetLocale() return 'enUS' end
    '''
)
lua_db.execute(DATABASE_SRC)
lua_db.execute(LOCALE_SRC)
lua_db.execute(
    '''
    local db = OldKraken.Database:Initialize()
    assert(db.settings.localizeItemLinks == true)
    db.settings.language = 'enUS'
    OldKraken.InitializeLocale(db)
    assert(OldKraken.Translate('Назви посилань у чаті') == 'Chat link names')

    -- Existing SavedVariables with explicit false must preserve false
    OldKrakenDB = { schemaVersion = 3, settings = { localizeItemLinks = false } }
    local dbPreserved = OldKraken.Database:Initialize()
    assert(dbPreserved.settings.localizeItemLinks == false)

    -- Existing SavedVariables without localizeItemLinks key receives default true
    OldKrakenDB = { schemaVersion = 3, settings = {} }
    local dbMigrated = OldKraken.Database:Initialize()
    assert(dbMigrated.settings.localizeItemLinks == true)
    '''
)


# 17: Post-update via TransformMessages (debounced, noRequest, failure/unrelated guards, secret guard, LATE_TTL)
lua_post = make_client(
    '''
    NUM_CHAT_WINDOWS = 3
    scheduledTimers = {}
    transformCalls = 0
    C_Timer = {
        After = function(delay, fn)
            scheduledTimers[#scheduledTimers + 1] = { delay = delay, fn = fn }
        end,
    }

    local function makeChatFrame(entries)
        return {
            entries = entries,
            TransformMessages = function(self, pred, xform)
                transformCalls = transformCalls + 1
                for _, entry in ipairs(self.entries) do
                    if pred(entry) then
                        xform(entry)
                    end
                end
            end,
        }
    end

    local secretLine = '|Hitem:12345:0:0:0:0:0:0:0|h[SecretLine]|h'
    secretValues[secretLine] = true

    ChatFrame1 = makeChatFrame({
        { message = 'Перший: |cff0070dd|Hitem:12345:0:0:0:0:0:0:0|h[Blue Sword]|h|r!' },
        { message = 'Інше повідомлення без предмета' },
        { message = secretLine },
    })
    ChatFrame2 = nil
    ChatFrame3 = makeChatFrame({
        { message = 'Шепіт: |cff0070dd|Hitem:12345:0:0:0:0:0:0:0|h[Blue Sword]|h|r' },
    })
    '''
)
lua_post.execute(
    '''
    local filter = registered['CHAT_MSG_GUILD']

    -- 1. Uncached item in chat passes through and registers in late queue
    local n = select('#', filter(nil, 'CHAT_MSG_GUILD', ChatFrame1.entries[1].message, 'Bob'))
    assert(n == 1 and requestCalls == 1)

    -- 2. Unrelated item load (not seen in chat) must NOT schedule TransformMessages
    itemNames[44444] = 'Чужий предмет'
    eventHandler(nil, 'ITEM_DATA_LOAD_RESULT', 44444, true)
    assert(#scheduledTimers == 0 and transformCalls == 0)

    -- 3. Failed load (success == false) clears late entry and does NOT schedule TransformMessages
    filter(nil, 'CHAT_MSG_GUILD', '|Hitem:22222:0:0:0:0:0:0:0|h[Missing]|h', 'Bob')
    assert(requestCalls == 2)
    eventHandler(nil, 'GET_ITEM_INFO_RECEIVED', 22222, false)
    assert(#scheduledTimers == 0 and transformCalls == 0)

    -- 4. Event with missing data inside fixShown does NOT call RequestLoadItemDataByID (noRequest = true)
    filter(nil, 'CHAT_MSG_GUILD', '|Hitem:33333:0:0:0:0:0:0:0|h[NoData]|h', 'Bob')
    assert(requestCalls == 3)
    eventHandler(nil, 'ITEM_DATA_LOAD_RESULT', 33333, true)
    assert(#scheduledTimers == 1 and scheduledTimers[1].delay == 0.25)
    scheduledTimers[1].fn()
    assert(requestCalls == 3 and transformCalls == 0)

    -- 5. Successful load updates ChatFrame1 and ChatFrame3 via TransformMessages without extra RequestLoadItemDataByID
    itemNames[12345] = 'Синій меч'
    eventHandler(nil, 'ITEM_DATA_LOAD_RESULT', 12345, true)
    assert(#scheduledTimers == 2)
    scheduledTimers[2].fn()
    assert(transformCalls == 2)
    assert(requestCalls == 3)
    assert(ChatFrame1.entries[1].message == 'Перший: |cff0070dd|Hitem:12345:0:0:0:0:0:0:0|h[Синій меч]|h|r!')
    assert(ChatFrame1.entries[2].message == 'Інше повідомлення без предмета')
    assert(ChatFrame3.entries[1].message == 'Шепіт: |cff0070dd|Hitem:12345:0:0:0:0:0:0:0|h[Синій меч]|h|r')

    -- 6. Disabled toggle during scheduled fixShown skips TransformMessages
    filter(nil, 'CHAT_MSG_GUILD', '|Hitem:55555:0:0:0:0:0:0:0|h[Off]|h', 'Bob')
    itemNames[55555] = 'Вимкнений'
    eventHandler(nil, 'GET_ITEM_INFO_RECEIVED', 55555, true)
    OldKraken.DB.settings.localizeItemLinks = false
    scheduledTimers[3].fn()
    assert(transformCalls == 2)

    -- 7. LATE_TTL (120s) expiration frees slots after 200 entries
    OldKraken.DB.settings.localizeItemLinks = true
    nowTime = 200
    for i = 1, 200 do
        filter(nil, 'CHAT_MSG_GUILD', '|Hitem:' .. (71000 + i) .. ':0:0:0:0:0:0:0|h[L]|h', 'Bob')
    end
    nowTime = 321
    filter(nil, 'CHAT_MSG_GUILD', '|Hitem:79999:0:0:0:0:0:0:0|h[FreshLate]|h', 'Bob')
    itemNames[79999] = 'Свіжий'
    eventHandler(nil, 'ITEM_DATA_LOAD_RESULT', 79999, true)
    scheduledTimers[#scheduledTimers].fn()
    assert(transformCalls == 4) -- fixShown ran TransformMessages on ChatFrame1 and ChatFrame3 for 79999
    '''
)


# 18: lateItems guards: missing RequestLoadItemDataByID, pcall error, MAX_PENDING full, already-pending, no C_Timer.After
lua_late_no_req = make_client(
    '''
    NUM_CHAT_WINDOWS = 1
    scheduledTimers = {}
    transformCalls = 0
    C_Timer = {
        After = function(delay, fn)
            scheduledTimers[#scheduledTimers + 1] = { delay = delay, fn = fn }
        end,
    }
    ChatFrame1 = {
        TransformMessages = function() transformCalls = transformCalls + 1 end,
    }
    C_Item.RequestLoadItemDataByID = nil
    '''
)
lua_late_no_req.execute(
    '''
    local filter = registered['CHAT_MSG_GUILD']
    filter(nil, 'CHAT_MSG_GUILD', '|Hitem:1001:0:0:0:0:0:0:0|h[NoReq]|h', 'Bob')
    itemNames[1001] = 'БезЗапиту'
    eventHandler(nil, 'ITEM_DATA_LOAD_RESULT', 1001, true)
    assert(#scheduledTimers == 0 and transformCalls == 0)
    '''
)

lua_late_err = make_client(
    '''
    NUM_CHAT_WINDOWS = 1
    scheduledTimers = {}
    transformCalls = 0
    C_Timer = {
        After = function(delay, fn)
            scheduledTimers[#scheduledTimers + 1] = { delay = delay, fn = fn }
        end,
    }
    ChatFrame1 = {
        TransformMessages = function() transformCalls = transformCalls + 1 end,
    }
    C_Item.RequestLoadItemDataByID = function() error('req fail') end
    '''
)
lua_late_err.execute(
    '''
    local filter = registered['CHAT_MSG_GUILD']
    filter(nil, 'CHAT_MSG_GUILD', '|Hitem:1002:0:0:0:0:0:0:0|h[ErrReq]|h', 'Bob')
    itemNames[1002] = 'Помилка'
    eventHandler(nil, 'ITEM_DATA_LOAD_RESULT', 1002, true)
    assert(#scheduledTimers == 0 and transformCalls == 0)
    '''
)

lua_late_cap_and_dup = make_client(
    '''
    NUM_CHAT_WINDOWS = 1
    scheduledTimers = {}
    transformCalls = 0
    C_Timer = {
        After = function(delay, fn)
            scheduledTimers[#scheduledTimers + 1] = { delay = delay, fn = fn }
        end,
    }
    ChatFrame1 = {
        entries = {
            { message = 'Чат: |Hitem:90001:0:0:0:0:0:0:0|h[First]|h' },
        },
        TransformMessages = function(self, pred, xform)
            transformCalls = transformCalls + 1
            for _, entry in ipairs(self.entries) do
                if pred(entry) then xform(entry) end
            end
        end,
    }
    '''
)
lua_late_cap_and_dup.execute(
    '''
    local filter = registered['CHAT_MSG_GUILD']
    -- Fill MAX_PENDING = 200 (90001 is #1)
    for i = 1, 200 do
        filter(nil, 'CHAT_MSG_GUILD', '|Hitem:' .. (90000 + i) .. ':0:0:0:0:0:0:0|h[P]|h', 'Bob')
    end
    assert(requestCalls == 200)

    -- 201st item hits MAX_PENDING -> not requested and NOT added to lateItems
    filter(nil, 'CHAT_MSG_GUILD', '|Hitem:99999:0:0:0:0:0:0:0|h[Over]|h', 'Bob')
    assert(requestCalls == 200)
    itemNames[99999] = 'ПонадЛіміт'
    eventHandler(nil, 'ITEM_DATA_LOAD_RESULT', 99999, true)
    assert(#scheduledTimers == 0 and transformCalls == 0)

    -- Already-pending item (90001) sent again while pending: markLate remains allowed and updates ChatFrame1
    filter(nil, 'CHAT_MSG_GUILD', '|Hitem:90001:0:0:0:0:0:0:0|h[First]|h', 'Bob')
    assert(requestCalls == 200)
    itemNames[90001] = 'ПершийЛокалізований'
    eventHandler(nil, 'ITEM_DATA_LOAD_RESULT', 90001, true)
    assert(#scheduledTimers == 1)
    scheduledTimers[1].fn()
    assert(transformCalls == 1)
    assert(ChatFrame1.entries[1].message == 'Чат: |Hitem:90001:0:0:0:0:0:0:0|h[ПершийЛокалізований]|h')
    '''
)

lua_no_timer = make_client(
    '''
    NUM_CHAT_WINDOWS = 1
    transformCalls = 0
    C_Timer = nil
    ChatFrame1 = {
        entries = { { message = '|Hitem:1003:0:0:0:0:0:0:0|h[NoTimer]|h' } },
        TransformMessages = function() transformCalls = transformCalls + 1 end,
    }
    '''
)
lua_no_timer.execute(
    '''
    local filter = registered['CHAT_MSG_GUILD']
    filter(nil, 'CHAT_MSG_GUILD', '|Hitem:1003:0:0:0:0:0:0:0|h[NoTimer]|h', 'Bob')
    itemNames[1003] = 'БезТаймера'
    eventHandler(nil, 'ITEM_DATA_LOAD_RESULT', 1003, true)
    assert(transformCalls == 0)
    '''
)

# 20: Missing C_Timer.After never holds message on ChatFrame1
lua_held_no_timer = make_client(
    '''
    delivered = {}
    C_Timer = nil
    ChatFrame1 = {
        MessageEventHandler = function(self, event, msg, sender, ...)
            local filter = registered[event]
            local drop, newMsg = filter(self, event, msg, sender, ...)
            if not drop then
                delivered[#delivered + 1] = { event = event, msg = newMsg or msg, sender = sender }
            end
        end,
    }
    '''
)
lua_held_no_timer.execute(
    '''
    ChatFrame1:MessageEventHandler('CHAT_MSG_GUILD', 'NoTimer |Hitem:55007:0:0:0:0:0:0:0|h[Raw]|h', 'Max')
    assert(#delivered == 1)
    '''
)

# 21: When ChatFrame.TransformMessages exists (WoW Forever 1.60.1), uncached messages pass through immediately and update in-place
lua_tm = make_client(
    '''
    delivered = {}
    scheduledTimers = {}
    C_Timer = {
        After = function(delay, fn)
            scheduledTimers[#scheduledTimers + 1] = { delay = delay, fn = fn }
        end,
    }
    ChatFrame1 = {
        MessageEventHandler = function(self, event, msg, sender, ...)
            local filter = registered[event]
            local drop, newMsg = filter(self, event, msg, sender, ...)
            if not drop then
                delivered[#delivered + 1] = { message = newMsg or msg, sender = sender }
            end
        end,
        TransformMessages = function(self, pred, fn)
            for _, entry in ipairs(delivered) do
                if pred(entry) then
                    fn(entry)
                end
            end
        end,
    }
    '''
)
lua_tm.execute(
    '''
    ChatFrame1:MessageEventHandler('CHAT_MSG_GUILD', '|cnIQ1:|Hitem:4387:0:0:0:0:0:0:0|h[Discombobulator Ray]|h|r', 'Halloween')
    assert(#delivered == 1, 'message must appear immediately when TransformMessages is available')
    assert(delivered[1].message:find('Discombobulator Ray', 1, true) ~= nil)
    itemNames[4387] = 'Diskombobulatorstrahl'
    eventHandler(nil, 'GET_ITEM_INFO_RECEIVED', 4387, true)
    assert(#scheduledTimers == 1)
    scheduledTimers[1].fn()
    assert(delivered[1].message:find('Diskombobulatorstrahl', 1, true) ~= nil, 'TransformMessages must update shown message in-place')
    '''
)

# 23: Real WoW Forever 1.60.1 TransformMessages signature: passes (message, r, g, b, ...) and expects (newMessage, r, g, b, ...)
lua_tm_str = make_client(
    '''
    delivered = {}
    scheduledTimers = {}
    C_Timer = {
        After = function(delay, fn)
            scheduledTimers[#scheduledTimers + 1] = { delay = delay, fn = fn }
        end,
    }
    ChatFrame1 = {
        MessageEventHandler = function(self, event, msg, sender, ...)
            local filter = registered[event]
            local drop, newMsg = filter(self, event, msg, sender, ...)
            if not drop then
                delivered[#delivered + 1] = { msg = newMsg or msg, r = 0.67, g = 0.67, b = 1.0, extra = 'party' }
            end
        end,
        TransformMessages = function(self, pred, fn)
            for _, entry in ipairs(delivered) do
                if pred(entry.msg, entry.r, entry.g, entry.b, entry.extra) then
                    local newMsg, r, g, b, extra = fn(entry.msg, entry.r, entry.g, entry.b, entry.extra)
                    entry.msg = newMsg
                    entry.r, entry.g, entry.b, entry.extra = r, g, b, extra
                end
            end
        end,
    }
    '''
)
lua_tm_str.execute(
    '''
    ChatFrame1:MessageEventHandler('CHAT_MSG_PARTY_LEADER', '|cnIQ2:|Hitem:6395::::::::33:253::::::::Player-6945-00C32D57:|h[Silver-thread Amice]|h|r', 'Unbound Greed')
    assert(#delivered == 1 and delivered[1].msg:find('Silver-thread Amice', 1, true) ~= nil)
    itemNames[6395] = 'Silberfadenamicia'
    eventHandler(nil, 'GET_ITEM_INFO_RECEIVED', 6395, true)
    assert(#scheduledTimers == 1)
    scheduledTimers[1].fn()
    assert(delivered[1].msg:find('Silberfadenamicia', 1, true) ~= nil, 'string-based TransformMessages must localize in-place')
    assert(delivered[1].r == 0.67 and delivered[1].g == 0.67 and delivered[1].b == 1.0 and delivered[1].extra == 'party', 'TransformMessages must preserve all extra return arguments')
    '''
)

# Model the 243 public API: AddModifier always creates a new wrapper; display
# runs on a copy, and invalidation renders the unchanged backing message again.
CHATTY_SETUP = '''
wrappers, backing, display, invalidations = {}, {}, {}, {}
Chattynator = { API = {} }
function Chattynator.API.AddModifier(fn)
    local wrapper = function(data)
        local ok = pcall(fn, data)
        if not ok then error('modifier would have been removed') end
    end
    wrappers[#wrappers + 1] = wrapper
end
local function copyTable(data)
    local copy = {}
    for k, v in pairs(data) do copy[k] = type(v) == 'table' and copyTable(v) or v end
    return copy
end
function render(id)
    local copy = copyTable(backing[id])
    for _, wrapper in ipairs(wrappers) do wrapper(copy) end
    display[id] = copy
end
function Chattynator.API.InvalidateMessage(id)
    assert(type(id) == 'string')
    invalidations[#invalidations + 1] = id
    if backing[id] then render(id) end
end
'''

lua_chatty = make_client(CHATTY_SETUP)
lua_chatty.execute('''
assert(#wrappers == 1)
eventHandler(nil, 'PLAYER_LOGIN')
eventHandler(nil, 'ADDON_LOADED', 'Chattynator')
assert(#wrappers == 1, 'repeated registration must not add wrappers')
local first = '|Hitem:401:0:0:0:0:0:0:0|h[One]|h'
local second = '|Hitem:402:0:0:0:0:0:0:0|h[Two]|h'
local original = first .. ' ' .. second
local called = 0
local frame = { MessageEventHandler = function() called = called + 1 end }
local drop = registered.CHAT_MSG_GUILD(frame, 'CHAT_MSG_GUILD', original, 'Alice')
assert(drop == false and called == 0, 'initial event must pass without replay')
backing.l1 = { id = 'l1', text = original, type = 'GUILD', event = 'CHAT_MSG_GUILD',
    player = 'Alice', channel = 'Guild', extra = 47,
    typeInfo = { type = 'GUILD', event = 'CHAT_MSG_GUILD', player = { name = 'Alice' }, channel = 'Guild' } }
render('l1')
render('l1') -- same message/item associations must be deduplicated
assert(display.l1.text == original and #invalidations == 0)
itemNames[401] = 'Один'
eventHandler(nil, 'GET_ITEM_INFO_RECEIVED', 401, true)
assert(#invalidations == 1 and invalidations[1] == 'l1')
assert(display.l1.text == '|Hitem:401:0:0:0:0:0:0:0|h[Один]|h ' .. second)
assert(backing.l1.text == original)
assert(display.l1.type == 'GUILD' and display.l1.event == 'CHAT_MSG_GUILD')
assert(display.l1.id == 'l1' and display.l1.player == 'Alice' and display.l1.channel == 'Guild' and display.l1.extra == 47)
assert(display.l1.typeInfo.type == 'GUILD' and display.l1.typeInfo.event == 'CHAT_MSG_GUILD')
assert(display.l1.typeInfo.player.name == 'Alice' and display.l1.typeInfo.channel == 'Guild')
eventHandler(nil, 'GET_ITEM_INFO_RECEIVED', 401, true)
assert(#invalidations == 1)
itemNames[402] = 'Два'
eventHandler(nil, 'ITEM_DATA_LOAD_RESULT', 402, true)
assert(#invalidations == 2 and invalidations[2] == 'l1')
assert(display.l1.text:find('[Один]', 1, true) and display.l1.text:find('[Два]', 1, true))
assert(backing.l1.text == original and called == 0)

backing.fail = { id = 'fail', text = '|Hitem:403:0:0:0:0:0:0:0|h[Fail]|h' }
render('fail')
eventHandler(nil, 'GET_ITEM_INFO_RECEIVED', 403, false)
itemNames[403] = 'Пізніше'
eventHandler(nil, 'GET_ITEM_INFO_RECEIVED', 403, true)
assert(#invalidations == 2, 'failed associations must be removed')

backing.off = { id = 'off', text = '|Hitem:404:0:0:0:0:0:0:0|h[Off]|h' }
render('off')
OldKraken.DB.settings.localizeItemLinks = false
render('off')
itemNames[404] = 'Вимкнено'
eventHandler(nil, 'GET_ITEM_INFO_RECEIVED', 404, true)
assert(display.off.text == backing.off.text and #invalidations == 2)

OldKraken.DB.settings.localizeItemLinks = true
backing.secret = { id = 'secret', text = '|Hitem:405:0:0:0:0:0:0:0|h[Secret]|h' }
secretValues[backing.secret.text] = true
render('secret')
function issecretvalue() error('unavailable') end
render('secret')
assert(#wrappers == 1 and #invalidations == 2)
''')

lua_chatty_limits = make_client(CHATTY_SETUP)
lua_chatty_limits.execute('''
local text = '|Hitem:501:0:0:0:0:0:0:0|h[One]|h'
for i = 1, 201 do
    local id = 'l' .. i
    backing[id] = { id = id, text = text }
    render(id)
end
backing.l1 = nil -- simulate eviction from Chattynator
itemNames[501] = 'Один'
eventHandler(nil, 'GET_ITEM_INFO_RECEIVED', 501, true)
assert(#invalidations == 200, 'association cap must be enforced')

nowTime = 200
backing.old = { id = 'old', text = '|Hitem:502:0:0:0:0:0:0:0|h[Old]|h' }
render('old')
nowTime = 321
itemNames[502] = 'Новий'
eventHandler(nil, 'GET_ITEM_INFO_RECEIVED', 502, true)
assert(#invalidations == 200, 'expired associations must not be invalidated')
''')

lua_chatty_late = make_client('Chattynator = nil')
lua_chatty_late.execute(CHATTY_SETUP + '''
eventHandler(nil, 'ADDON_LOADED', 'Chattynator')
eventHandler(nil, 'PLAYER_LOGIN')
assert(#wrappers == 1, 'late API must register exactly once')
local before = getInfoCalls
backing.plain = { id = 'plain', text = 'ordinary text' }
render('plain')
assert(getInfoCalls == before and #invalidations == 0)
''')

lua_chatty_errors = make_client(CHATTY_SETUP + '''
local add = Chattynator.API.AddModifier
Chattynator.API.AddModifier = function(fn) add(fn); error('after registration') end
''')
lua_chatty_errors.execute('''
eventHandler(nil, 'PLAYER_LOGIN')
assert(#wrappers == 1, 'a failing registration must not install twice')
backing.msg = { id = 'msg', text = '|Hitem:701:0:0:0:0:0:0:0|h[One]|h' }
render('msg')
Chattynator.API.InvalidateMessage = function() error('API unavailable') end
itemNames[701] = 'Один'
eventHandler(nil, 'GET_ITEM_INFO_RECEIVED', 701, true)
assert(#wrappers == 1)
inaccessibleValues.msg = true
render('msg')
assert(#wrappers == 1)
''')

# Exercise the actual order: filter, ingestion/backing store, copied display.
lua_pipeline = make_client(CHATTY_SETUP)
lua_pipeline.execute('''
local entries, eventCalls = 0, 0
local frame = { MessageEventHandler = function() error('unexpected replay') end }
local function receive(id, text)
    eventCalls = eventCalls + 1
    local drop, filtered, sender = registered.CHAT_MSG_GUILD(frame, 'CHAT_MSG_GUILD', text, 'Alice')
    assert(not drop)
    -- Chattynator uses original args when the filter supplies no replacement.
    local ingested = filtered or text
    backing[id] = { id = id, text = ingested, typeInfo = {
        type = 'GUILD', event = 'CHAT_MSG_GUILD', player = { name = sender or 'Alice' },
        channel = { name = 'Guild', index = 2 } }, extra = 17 }
    entries = entries + 1
    render(id)
end
local cached = '|Hitem:810:0:0:0:0:0:0:0|h[Original]|h'
itemNames[810] = 'Cached name'
receive('cached', cached)
assert(backing.cached.text == cached and display.cached.text:find('[Cached name]', 1, true))
assert(display.cached.typeInfo.type == 'GUILD' and display.cached.typeInfo.event == 'CHAT_MSG_GUILD')
assert(display.cached.typeInfo.player.name == 'Alice' and display.cached.typeInfo.channel.index == 2 and display.cached.extra == 17)
assert(#invalidations == 0 and eventCalls == 1 and entries == 1)

local original = '|Hitem:811:0:0:0:0:0:0:0|h[First]|h / |Hitem:812:0:0:0:0:0:0:0|h[Second]|h'
receive('uncached', original)
assert(backing.uncached.text == original and display.uncached.text == original)
itemNames[811] = 'First local'
eventHandler(nil, 'GET_ITEM_INFO_RECEIVED', 811, true)
assert(#invalidations == 1 and invalidations[1] == 'uncached')
assert(display.uncached.text:find('[First local]', 1, true) and display.uncached.text:find('[Second]', 1, true))
assert(backing.uncached.text == original)
itemNames[812] = 'Second local'
eventHandler(nil, 'ITEM_DATA_LOAD_RESULT', 812, true)
assert(#invalidations == 2 and invalidations[2] == 'uncached')
assert(display.uncached.text:find('[First local]', 1, true) and display.uncached.text:find('[Second local]', 1, true))
assert(backing.uncached.text == original and backing.cached.text == cached)
assert(display.uncached.typeInfo.type == 'GUILD' and display.uncached.typeInfo.event == 'CHAT_MSG_GUILD')
assert(entries == 2 and eventCalls == 2 and #wrappers == 1)

-- Already processed Chattynator displays are cached: changing the setting
-- alone does not invalidate them. A subsequent render starts from backing data.
OldKraken.DB.settings.localizeItemLinks = false
assert(display.cached.text:find('[Cached name]', 1, true))
render('cached')
assert(display.cached.text == cached and backing.cached.text == cached)
OldKraken.DB.settings.localizeItemLinks = true
render('cached')
assert(display.cached.text:find('[Cached name]', 1, true) and backing.cached.text == cached)

local hidden = '|Hitem:813:0:0:0:0:0:0:0|h[Secret]|h'
secretValues[hidden] = true
receive('secret', hidden)
assert(backing.secret.text == hidden and display.secret.text == hidden and #wrappers == 1)
function canaccessvalue() error('inaccessible') end
receive('inaccessible', '|Hitem:814:0:0:0:0:0:0:0|h[Bad]|h')
assert(backing.inaccessible.text == display.inaccessible.text and #wrappers == 1)
''')

# While Chattynator is loaded but its public API is missing, fail safe. The
# public addon-load checks cover initialization and the legacy client API.
lua_check = make_client('''
C_AddOns = { IsAddOnLoaded = function(name) return name == 'Chattynator' end }
''')
lua_check.execute('''
itemNames[900] = 'Localized'
local text = '|Hitem:900:0:0:0:0:0:0:0|h[Original]|h'
local drop, replacement = registered.CHAT_MSG_GUILD(nil, 'CHAT_MSG_GUILD', text, 'Alice')
assert(drop == false and replacement == nil and getInfoCalls == 0)
C_AddOns.IsAddOnLoaded = function() error('unavailable') end
drop, replacement = registered.CHAT_MSG_GUILD(nil, 'CHAT_MSG_GUILD', text, 'Alice')
assert(drop == false and replacement == nil)
C_AddOns = nil
function IsAddOnLoaded(name) return name == 'Chattynator' end
drop, replacement = registered.CHAT_MSG_GUILD(nil, 'CHAT_MSG_GUILD', text, 'Alice')
assert(drop == false and replacement == nil)
IsAddOnLoaded = function() return false end
drop, replacement = registered.CHAT_MSG_GUILD(nil, 'CHAT_MSG_GUILD', text, 'Alice')
assert(drop == false and replacement:find('[Localized]', 1, true))
''')

# Chattynator async resolution with two variants sharing the same itemID
lua_chatty_variants = make_client(CHATTY_SETUP)
lua_chatty_variants.execute('''
backing.v1 = { id = 'v1', text = '|cff1eff00|Hitem:1520:0:0:0:0:0:12:0|h[Leather Boots of the Monkey]|h|r' }
backing.v2 = { id = 'v2', text = '|cff1eff00|Hitem:1520:0:0:0:0:0:13:0|h[Leather Boots of the Bear]|h|r' }
render('v1')
render('v2')
assert(requestCalls == 1 and requestedIds[1] == 1520)
assert(#invalidations == 0)

itemNames[1520] = 'Шкіряні чоботи'
itemNames['item:1520:0:0:0:0:0:12:0'] = 'Шкіряні чоботи мавпи'
itemNames['item:1520:0:0:0:0:0:13:0'] = 'Шкіряні чоботи'
eventHandler(nil, 'GET_ITEM_INFO_RECEIVED', 1520, true)
assert(#invalidations == 1 and invalidations[1] == 'v1')
assert(display.v1.text == '|cff1eff00|Hitem:1520:0:0:0:0:0:12:0|h[Шкіряні чоботи мавпи]|h|r')
assert(display.v2.text == backing.v2.text)
''')

# 24: Spell, talent (|Hspell:), enchant/recipe (|Henchant:), and quest (|Hquest:) localization
lua_multi = make_client('''
    spellLinks = {}
    spellLinkCalls = 0
    recipeLinks = {}
    recipeLinkCalls = 0
    questTitles = {}
    questTitleCalls = 0
    questRequestCalls = 0
    questRequestedIds = {}

    C_Spell = {
        GetSpellLink = function(id)
            spellLinkCalls = spellLinkCalls + 1
            return spellLinks[id]
        end,
    }
    C_TradeSkillUI = {
        GetRecipeLink = function(id)
            recipeLinkCalls = recipeLinkCalls + 1
            return recipeLinks[id]
        end,
    }
    C_QuestLog = {
        GetTitleForQuestID = function(id)
            questTitleCalls = questTitleCalls + 1
            return questTitles[id]
        end,
        RequestLoadQuestByID = function(id)
            questRequestCalls = questRequestCalls + 1
            questRequestedIds[#questRequestedIds + 1] = id
        end,
    }
''')
lua_multi.execute('''
    local filter = registered['CHAT_MSG_GUILD']

    -- Spell with rank preserved, active/passive talent via |Hspell:, enchant recipe via |Henchant:, cached quest via |Hquest:
    spellLinks[133] = '|cff71d5ff|Hspell:133:0|h[Fireball (Rank 1)]|h|r'
    spellLinks[19598] = '|cff71d5ff|Hspell:19598:0|h[Ferocity]|h|r'
    recipeLinks[1229432] = '|cffffd000|Henchant:1229432|h[Leatherworking: Camp Tent]|h|r'
    questTitles[504] = 'Crushridge Warmongers'

    local msgSpell = 'Cast |cff71d5ff|Hspell:133:0|h[Вогняна куля (Рівень 1)]|h|r and |cff71d5ff|Hspell:19598:0|h[Лють]|h|r'
    local hideS, outS = filter(nil, 'CHAT_MSG_GUILD', msgSpell, 'Alice')
    assert(hideS == false)
    assert(outS == 'Cast |cff71d5ff|Hspell:133:0|h[Fireball (Rank 1)]|h|r and |cff71d5ff|Hspell:19598:0|h[Ferocity]|h|r')

    -- Cache hit for spell (no extra API call)
    local callsBefore = spellLinkCalls
    local _, outS2 = filter(nil, 'CHAT_MSG_GUILD', msgSpell, 'Alice')
    assert(outS2 == outS and spellLinkCalls == callsBefore)

    -- Item-specific anti-downgrade guard (oldName starts with resolvedName .. ' ') MUST NOT block spell/enchant/quest
    spellLinks[19883] = '|cff71d5ff|Hspell:19883:0|h[Fireball]|h|r'
    local _, outNoAntiDowngrade = filter(nil, 'CHAT_MSG_GUILD', '|cff71d5ff|Hspell:19883:0|h[Fireball (Rank 1)]|h|r', 'Alice')
    assert(outNoAntiDowngrade == '|cff71d5ff|Hspell:19883:0|h[Fireball]|h|r')

    -- Enchant recipe link preserves profession prefix & payload
    local msgEnchant = 'Craft |cffffd000|Henchant:1229432|h[Кожевничество: Походный шатер]|h|r'
    local hideE, outE = filter(nil, 'CHAT_MSG_GUILD', msgEnchant, 'Bob')
    assert(hideE == false)
    assert(outE == 'Craft |cffffd000|Henchant:1229432|h[Leatherworking: Camp Tent]|h|r')

    -- Cached quest link
    local msgQuest = 'Do |cffffff00|Hquest:504:0|h[Разбойники из клана Камнелобов]|h|r'
    local hideQ, outQ = filter(nil, 'CHAT_MSG_GUILD', msgQuest, 'Charlie')
    assert(hideQ == false)
    assert(outQ == 'Do |cffffff00|Hquest:504:0|h[Crushridge Warmongers]|h|r')

    -- Unknown link type (e.g. |Hachievement:) and invalid IDs pass through untouched
    local msgUnknown = '|cffffff00|Hachievement:123:0|h[Some Achievement]|h|r |Hspell:0:0|h[BadZero]|h |Henchant:abc|h[BadAlpha]|h'
    local hideU, outU = filter(nil, 'CHAT_MSG_GUILD', msgUnknown, 'Dave')
    assert(hideU == false and outU == nil)

    -- Numeric ID collision prevention across item, spell, enchant, quest with identical ID = 777
    itemNames[777] = 'Item 777'
    spellLinks[777] = '|cff71d5ff|Hspell:777:0|h[Spell 777]|h|r'
    recipeLinks[777] = '|cffffd000|Henchant:777|h[Enchant: 777]|h|r'
    questTitles[777] = 'Quest 777'
    local msgCollision = '|Hitem:777:0:0:0:0:0:0:0|h[I]|h |Hspell:777:0|h[S]|h |Henchant:777|h[E]|h |Hquest:777:0|h[Q]|h'
    local hideC, outC = filter(nil, 'CHAT_MSG_GUILD', msgCollision, 'Eve')
    assert(hideC == false)
    assert(outC == '|Hitem:777:0:0:0:0:0:0:0|h[Item 777]|h |Hspell:777:0|h[Spell 777]|h |Henchant:777|h[Enchant: 777]|h |Hquest:777:0|h[Quest 777]|h')

    -- Mixed message with item + spell + enchant + quest
    local msgMixed = 'Mix: |cff1eff00|Hitem:777:0:0:0:0:0:0:0|h[OrigI]|h|r |cff71d5ff|Hspell:777:0|h[OrigS]|h|r |cffffd000|Henchant:777|h[OrigE]|h|r |cffffff00|Hquest:777:0|h[OrigQ]|h|r'
    local _, outMixed = filter(nil, 'CHAT_MSG_GUILD', msgMixed, 'Frank')
    assert(outMixed == 'Mix: |cff1eff00|Hitem:777:0:0:0:0:0:0:0|h[Item 777]|h|r |cff71d5ff|Hspell:777:0|h[Spell 777]|h|r |cffffd000|Henchant:777|h[Enchant: 777]|h|r |cffffff00|Hquest:777:0|h[Quest 777]|h|r')
''')

# 25: Fail-closed when spell/enchant/quest APIs are missing, error, or return nil/empty/secret
lua_fail = make_client('''
    C_Spell = { GetSpellLink = function() error('spell boom') end }
    C_TradeSkillUI = { GetRecipeLink = function() return '|cffffd000|Henchant:55|h[]|h|r' end }
    C_QuestLog = {
        GetTitleForQuestID = function() return nil end,
        RequestLoadQuestByID = function() error('quest req boom') end,
    }
''')
lua_fail.execute('''
    local filter = registered['CHAT_MSG_GUILD']
    local msg = '|Hspell:10:0|h[OrigS]|h |Henchant:55|h[OrigE]|h |Hquest:7:0|h[OrigQ]|h'
    local hide, out = filter(nil, 'CHAT_MSG_GUILD', msg, 'Alice')
    assert(hide == false and out == nil)

    -- Secret return values must also fail closed
    local sec = 'SECRET_LINK'
    secretValues[sec] = true
    C_Spell.GetSpellLink = function() return sec end
    C_TradeSkillUI.GetRecipeLink = function() return sec end
    C_QuestLog.GetTitleForQuestID = function() return sec end
    local hide2, out2 = filter(nil, 'CHAT_MSG_GUILD', msg, 'Alice')
    assert(hide2 == false and out2 == nil)
''')

# 26: Async quest loading via TransformMessages, negative result, dedup, and ID collision with item
lua_quest_async = make_client('''
    timers = {}
    C_Timer = {
        After = function(delay, fn)
            timers[#timers + 1] = { delay = delay, fn = fn }
        end,
    }
    questTitles = {}
    questRequestCalls = 0
    questRequestedIds = {}
    C_QuestLog = {
        GetTitleForQuestID = function(id) return questTitles[id] end,
        RequestLoadQuestByID = function(id)
            questRequestCalls = questRequestCalls + 1
            questRequestedIds[#questRequestedIds + 1] = id
        end,
    }
    chatLines = {}
    ChatFrame1 = {
        TransformMessages = function(_, predicate, transform)
            for idx, entry in ipairs(chatLines) do
                if predicate(entry) then
                    transform(entry)
                end
            end
        end,
    }
''')
lua_quest_async.execute('''
    local filter = registered['CHAT_MSG_GUILD']
    -- Uncached quest 7 and uncached item 7 (same numeric ID!)
    local qMsg = 'Quest: |cffffff00|Hquest:7:0|h[Зачистка лагеря Кобольдов]|h|r'
    local iMsg = 'Item: |cff1eff00|Hitem:7:0:0:0:0:0:0:0|h[Old Item 7]|h|r'
    chatLines[1] = { message = qMsg }
    chatLines[2] = { message = iMsg }

    local h1, o1 = filter(nil, 'CHAT_MSG_GUILD', qMsg, 'Alice')
    assert(h1 == false and o1 == nil)
    assert(questRequestCalls == 1 and questRequestedIds[1] == 7)
    -- Duplicate request while pending is deduplicated
    filter(nil, 'CHAT_MSG_GUILD', qMsg, 'Bob')
    assert(questRequestCalls == 1)

    local h2, o2 = filter(nil, 'CHAT_MSG_GUILD', iMsg, 'Alice')
    assert(h2 == false and o2 == nil)
    assert(requestCalls == 1 and requestedIds[1] == 7)

    -- Item event for ID 7 must NOT resolve or clear quest 7
    itemNames[7] = 'Localized Item 7'
    eventHandler(nil, 'GET_ITEM_INFO_RECEIVED', 7, true)
    assert(#timers == 1)
    timers[1].fn()
    assert(chatLines[2].message == 'Item: |cff1eff00|Hitem:7:0:0:0:0:0:0:0|h[Localized Item 7]|h|r')
    assert(chatLines[1].message == qMsg)

    -- Quest negative result clears pending so a subsequent request can fire again
    eventHandler(nil, 'QUEST_DATA_LOAD_RESULT', 7, false)
    assert(#timers == 1)
    filter(nil, 'CHAT_MSG_GUILD', qMsg, 'Charlie')
    assert(questRequestCalls == 2)

    -- Quest positive result resolves and updates shown message
    questTitles[7] = 'Kobold Camp Cleanup'
    eventHandler(nil, 'QUEST_DATA_LOAD_RESULT', 7, true)
    assert(#timers == 2)
    timers[2].fn()
    assert(chatLines[1].message == 'Quest: |cffffff00|Hquest:7:0|h[Kobold Camp Cleanup]|h|r')
''')

# 27: Chattynator async quest resolution
lua_chatty_quest = make_client(CHATTY_SETUP + '''
    questTitles = {}
    questRequestCalls = 0
    C_QuestLog = {
        GetTitleForQuestID = function(id) return questTitles[id] end,
        RequestLoadQuestByID = function(id) questRequestCalls = questRequestCalls + 1 end,
    }
''')
lua_chatty_quest.execute('''
    backing.q1 = { id = 'q1', text = '|cffffff00|Hquest:15:0|h[Охота на кобольдов]|h|r' }
    render('q1')
    assert(questRequestCalls == 1 and #invalidations == 0)
    questTitles[15] = 'Investigate Echo Ridge'
    eventHandler(nil, 'QUEST_DATA_LOAD_RESULT', 15, true)
    assert(#invalidations == 1 and invalidations[1] == 'q1')
    assert(display.q1.text == '|cffffff00|Hquest:15:0|h[Investigate Echo Ridge]|h|r')
''')

# 28: EllesmereUIChat unnamed ScrollingMessageFrame async refresh + forbidden guard
lua_ellesmere = make_client('''
    ellesmereLoaded = true
    C_AddOns = { IsAddOnLoaded = function(name) return name == 'EllesmereUIChat' and ellesmereLoaded end }
    timers = {}
    C_Timer = {
        After = function(delay, fn)
            timers[#timers + 1] = { delay = delay, fn = fn }
        end,
    }
    questTitles = {}
    C_QuestLog = {
        GetTitleForQuestID = function(id) return questTitles[id] end,
        RequestLoadQuestByID = function(id) end,
    }
    local shown = { '|cffffff00|Hquest:18:0|h[The Brotherhood]|h|r' }
    local smf = {
        IsForbidden = function() return false end,
        GetName = function() return nil end,
        IsObjectType = function(_, t) return t == 'ScrollingMessageFrame' end,
        TransformMessages = function(_, pred, xform)
            for i, m in ipairs(shown) do
                if pred(m) then
                    local updated = xform(m, 1, 1, 1, 'whisper')
                    if updated then shown[i] = updated end
                end
            end
        end,
    }
    local forbiddenContainer = {
        IsForbidden = function() return true end,
        GetChildren = function() error('forbidden') end,
    }
    local bgContainer = {
        IsForbidden = function() return false end,
        GetName = function() return nil end,
        GetChildren = function() return smf end,
    }
    UIParent = {
        GetChildren = function() return forbiddenContainer, bgContainer end,
    }
    function getShown() return shown[1] end
''')
lua_ellesmere.execute('''
    local filter = registered['CHAT_MSG_WHISPER']
    local keep, msg = filter(nil, 'CHAT_MSG_WHISPER', '|cffffff00|Hquest:18:0|h[The Brotherhood]|h|r', 'Sender')
    assert(keep == false and msg == nil)
    questTitles[18] = 'Bruderschaft der Diebe'
    eventHandler(nil, 'QUEST_DATA_LOAD_RESULT', 18, true)
    assert(#timers == 1)
    timers[1].fn()
    assert(getShown() == '|cffffff00|Hquest:18:0|h[Bruderschaft der Diebe]|h|r')
''')

# 29: EllesmereUIChat cached link avoids returning tainted args in filterChat and refreshes via C_Timer.After(0)
lua_ellesmere.execute('''
    itemNames[19019] = 'Громовержець'
    local msgCached = 'Лінк |cffff8000|Hitem:19019:0:0:0:0:0:0:0|h[Thunderfury]|h|r!'
    local smfShown = getShown()
    local keep2, out2 = registered['CHAT_MSG_WHISPER'](nil, 'CHAT_MSG_WHISPER', msgCached, 'Sender')
    assert(keep2 == false and out2 == nil, 'EllesmereUIChat filterChat must not return modified args into MessageEventHandler')
    assert(#timers == 2 and timers[2].delay == 0)
    -- Simulate Blizzard adding the original message to the frame before timer fires
    local target = UIParent
    local _, bg = target:GetChildren()
    local smf = bg:GetChildren()
    local origTransform = smf.TransformMessages
    local updatedMsg = nil
    smf.TransformMessages = function(_, pred, xform)
        if pred(msgCached) then
            updatedMsg = xform(msgCached, 1, 1, 1, 'whisper')
        end
    end
    timers[2].fn()
    smf.TransformMessages = origTransform
    assert(updatedMsg == 'Лінк |cffff8000|Hitem:19019:0:0:0:0:0:0:0|h[Громовержець]|h|r!')
''')

# 30: Secret vararg in ... (e.g. secret whisper sender) short-circuits filterChat cleanly
lua_secret_arg = make_client('''
    itemNames[19019] = 'Громовержець'
    secretValues['SECRET_SENDER'] = true
''')
lua_secret_arg.execute('''
    local filter = registered['CHAT_MSG_WHISPER']
    local msg = '|cffff8000|Hitem:19019:0:0:0:0:0:0:0|h[Thunderfury]|h|r'
    local keep, out = filter(nil, 'CHAT_MSG_WHISPER', msg, 'SECRET_SENDER')
    assert(keep == false and out == nil, 'filterChat must not re-pass secret varargs')
    local keepOk, outOk, senderOk = filter(nil, 'CHAT_MSG_WHISPER', msg, 'VisibleSender')
    assert(keepOk == false and senderOk == 'VisibleSender')
    assert(string.find(outOk, '[Громовержець]', 1, true) ~= nil)
''')

# 31: EllesmereUIChat converts [link] -> (link) in displayed history; TransformMessages must localize (...)-bracketed links
lua_ellesmere.execute('''
    questTitles[19] = 'WANTED: Incinerator Gar\\'im'
    local msgRaw = '|cffffff00|Hquest:19:19|h[РАЗЫСКИВАЕТСЯ: Испепелитель Гар\\'им]|h|r'
    local msgEllesmere = '|cffffff00|Hquest:19:19|h(РАЗЫСКИВАЕТСЯ: Испепелитель Гар\\'им)|h|r'
    local keep3, out3 = registered['CHAT_MSG_GUILD'](nil, 'CHAT_MSG_GUILD', msgRaw, 'Sender')
    assert(keep3 == false and out3 == nil)
    local target = UIParent
    local _, bg = target:GetChildren()
    local smf = bg:GetChildren()
    local origTransform = smf.TransformMessages
    local updatedMsg = nil
    smf.TransformMessages = function(_, pred, xform)
        if pred(msgEllesmere) then
            updatedMsg = xform(msgEllesmere, 1, 1, 1, 'guild')
        end
    end
    timers[#timers].fn()
    smf.TransformMessages = origTransform
    assert(updatedMsg == '|cffffff00|Hquest:19:19|h(WANTED: Incinerator Gar\\'im)|h|r', 'EllesmereUIChat ()-bracketed quest link must localize')
    -- Mismatched brackets must not be touched
    assert(OldKraken.ItemLinkLocale:LocalizeMessage('|cffffff00|Hquest:19:19|h(РАЗЫСКИВАЕТСЯ: Испепелитель Гар\\'им]|h|r', true) == nil)
''')

print('ItemLinkLocale checks passed')
