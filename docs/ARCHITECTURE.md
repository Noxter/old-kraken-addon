# Old Kraken — архітектура (довідник)

Це продовження `AGENTS.md`, а не самостійний файл правил. Ядро жорстких
інваріантів і заборон лишається в `AGENTS.md`; тут — детальні описи транспорту,
модулів, команд і тестової інфраструктури. Номери секцій збережено з оригінального
`AGENTS.md`, щоб посилання на кшталт «див. §11» не ламалися.

Читай релевантну секцію, коли працюєш із відповідним кодом; інші секції не потрібно
тримати в контексті постійно.

## 6. Транспорт: `Communication.lua`

Уся широкомовна комунікація йде через гільдійний канал (`'GUILD'`), крім групової трансляції рейдових кулдаунів і вивчених талант-КД (`RCD`, `RCDK`, `GROUP_BROADCAST_KINDS`, канал `'RAID'` або `'PARTY'` без фолбеку в `'GUILD'`). Для адресних типів `UNICAST_KINDS` (`WRGET`, `WRPAGE`, `GRALT`, `STAPP`, `STAPPILVL`, `STRESP`, `STFAINV`, `STFAINVR`) використовується `'WHISPER'`: `WRGET`/`WRPAGE` мають фолбек у `'GUILD'` для старих/невідомих версій або `self`, адресований `GRALT` без сумісного `'WHISPER'` відкидається без фолбеку, а `STAPP`/`STAPPILVL`/`STRESP`/`STFAINV`/`STFAINVR` є `WHISPER`-only. На прийомі `'WHISPER'` приймаються лише дозволені `GF2^`-типи від відправників із підтвердженою `GUILD`-присутністю; `GRALT` додатково вимагає версію `>= 0.5.8-alpha.2` (`WHISPER_MIN_VERSION`). На прийомі `'RAID'`/`'PARTY'` приймаються лише `GROUP_BROADCAST_KINDS` (`RCD`, `RCDK`) із валідацією `sender`. Невідомі/некоректні `GF2`-типи відхиляються до реєстрації presence. Детальну матрицю сумісності між версіями див. у `docs/PROTOCOL_COMPATIBILITY.md`. Канал `'CHANNEL'` не використовується.

### Кадр

- Префікс: **`OLDKRKN`** (`PREFIX`), реєструється один раз на `PLAYER_LOGIN` через `C_ChatInfo.RegisterAddonMessagePrefix`.
- Формат: **`GF2^KIND^ID^PART^COUNT^HEX`** (розділювач `^`).
- `ID` = `sessionID..'-'..messageSequence`, де `sessionID = GetServerTime()..'-'..random(100000,999999)`. На прийомі `#id <= 32`.
- `HEX` — кожен байт payload як `%02X`. Це зберігає UTF-8 і звільняє розділювачі.
- **Коментар у `Encode` каже «GF1 payloads…» — це помилка формулювання**, тег кадру — `GF2`. Не вирівнюй код під коментар.

### Ліміти

| Ліміт | Значення | Де |
|---|---|---|
| Байтів на частину (`PART_BYTES`) | 80 | const |
| Частин на передачу (`MAX_PARTS`) | 32 | const |
| Payload на передачу | **2560 B** (80×32) | `SendProtocol` + прийом + `_unpackFields` |
| Цілий кадр | **240 B** | send / enqueue / receive |
| Sender-рядок | 128 B | прийом (тихо дропає, **без** `invalid++`) |
| Рядок версії presence | 48 B | прийом |
| `MAX_QUEUE` | 4096 | const |
| `ACTION_RESERVE` | 256 | const |
| `BACKGROUND_LIMIT` | 3840 (queue − reserve) | const |
| `MAX_ASSEMBLIES` | 1024 одночасних збірок | const |
| `CACHE_LIMIT` / `CACHE_TTL` | 4096 / 120 с | const |

**Обмеження `#payload > PART_BYTES*MAX_PARTS` — 2560 B.** Будь-який новий тип повідомлення мусить уміщатися; інакше розбивай на сторінки (як `WRPAGE`) або скорочуй (як `fits()` у `WorkshopOrders`, що перевіряє `≤2560` перед відправкою).

### Пріоритети й черга

- Пріоритети (`PRIORITY`): **0** — дії (`JOIN`, `RESPONSE`, `CANCEL`, `LFGCAN`, `CEVRSVP`, `CEVACT`, `CVCANCEL`, `WOREQ`, `WOACT`, `WOPAY`, `WOPAYR`, `WORESULT`, `WORESR`, `STAPP`, `STAPPILVL`, `STRESP`, `STDEL`, `STFAINV`, `STFAINVR`, `RCD`); **1** — знімки (`ANNOUNCE`, `UPDATE`, `BUMP`, `LFGPUB`, `LFGSYNC`, `WORDER`, `CVNEW`, `CVSTATE`, `CEVENT`, `CEVAST`, `CEVMETA`, `STNEW`, `STUPD`, `STSYNC`, `STFA`, `STFARELAY`, `STFAILVL`, `RCDK`); **2** — решта.
- `Pump` (тікер **0,7 с**) бере найменший пріоритет, `break` на 0.
- **Правило порядку: «знімок ніколи не має обганяти рішення, яке на нього посилається»** — `GROUP_SNAPSHOTS = {ANNOUNCE, UPDATE, SYNC, CANCEL, BUMP}` переставляються перед рішенням через `job.recordKey` (перші два запакованих поля). Не ламай це.
- Черга обмежена: пріоритет 0 → до `MAX_QUEUE`, інакше до `BACKGROUND_LIMIT`. Переповнення → `stats.backpressure++`, `false, 'queue full'`.
- **Дедуп:** `pendingTransmissions[guild\001kind\001channel\001dest\001payload]` — повторна постановка того самого payload у той самий канал/адресат повертає наявний id.
- **Backoff:** при невдачі `backoff = min(60, backoff==0 and 2 or backoff*2)` + джиттер; для жорстких помилок відправки (`entryError`) передача припиняється після `MAX_ERROR_ATTEMPTS = 5` спроб, тоді як шляхи `deferEntry` (API недоступний / тротлінг) ліміту спроб не мають. (`README.md` у розділі про чергу каже «обмеження 50 … не більше п'яти спроб» — застаріло лише обмеження черги 50.)
- **Replay multipart:** якщо передача триває ≥ **90 с** — усі частини знімаються, `startedAt` скидається, повний набір ставиться в чергу знову (`stats.restarted++`).
- **Тротлінг на боці виклику:** модулі ставлять у чергу лише коли `#comm.queue <= 8` (перевіряй це у своєму коді, якщо додаєш новий масовий відправник).

### Прийом

- Ключ збірки — `sender .. '\001' .. id`.
- Валідація: regex кадру, відомий kind, `#id ≤ 32`, `count` ∈ 1..32, `part` ∈ 1..count, декодований payload, `#payload ≤ 80`, не-остання частина рівно 80.
- Розбіжність kind/count між частинами → збірка відкидається. Конфліктна дубльована частина → відкидається. Завершений id, що прийшов знову → ігнорується.
- Обробник викликається під `pcall`; помилка → `stats.invalid++` + повідомлення в чат. **Один зламаний обробник не має валити інші** — не прибирай `pcall`.

### Типи повідомлень: закритий whitelist

`VALID_TYPES` — **закритий перелік**; `RegisterHandler` відхиляє невідомий kind, нефункцію і дублікат. **61 тип.**

Додаєш новий тип — обов'язково:
1. дописати в `VALID_TYPES`;
2. зареєструвати обробник у своєму модулі (на file scope);
3. додати в `PRIORITY`, якщо це дія або знімок;
4. задокументувати порядок полів payload (див. нижче).

Порядок полів за модулями (payload — вивід `_pack`, якщо не вказано інше):

- **Group Finder** (`GroupFinderIntegration`): `ANNOUNCE`/`UPDATE`/`SYNC`/`CANCEL`/`BUMP` → `EncodeGroup`; `JOIN` → `applicationFields`; `RESPONSE` → `{owner,id,applicant,decision,version}`; `QUERY` → `""`; `LFGPUB`/`LFGSYNC` → `{owner,rev,level,classFile,roleMask,dungeonsCSV}`; `LFGCAN` → `{owner,rev}`.
- **Guild Events**: `CEVENT`/`CVNEW`/`CVCANCEL`/`CVSTATE` → `encode(e)` = `{id,owner,rev,when,kind,size,cancelled,title,description,n,(name,role)×n,activity,statusCodes}` (maxFields 212); `CEVRSVP` → `{owner,id,role,version[,roleCode]}`; `CEVAST` → `{eventID,assistantRev,count,name1..nameK}` (maxFields 13, ≤10 асистентів); `CEVACT` → `{owner,eventID,requestID,'desc',description}` або `{owner,eventID,requestID,'decide',targetName,status}` (maxFields 6, ≤600 B); `CEVQUERY` → `""`.
- **Workshop (професії)**: `WKPROF` → `{timestamp,n,(id,rank,maximum)×n}` (maxFields 38); `WKRELAY` → `{owner,professionPayload}`; `WKQUERY` → `""`.
- **Workshop (рецепти)**: `WRQUERY` → `{token,query}`; `WRBATCH` → `{sender,token,rows…}` (maxFields 98); `WRRESULT` → 8 полів; `WRLEARN`/`WRFORGET` → 6 полів.
- **Workshop (синк)**: `WRQ` → `""`; `WRIDX` → `{target,owner,rev,count}`; `WRGET` → `{provider,owner,rev}`; `WRPAGE` → `{target,owner,rev,part,total,rows…}` (maxFields 117).
- **Workshop (замовлення)**: `WORDER`/`WORELAY` → `encode(o)` (maxFields 80); `WOREQ` → `{owner,id,action,version,assignment}`; `WOPAY` → `{owner,id,assignment,amount}`; `WOERROR` → 5 полів; `WOQUERY` → `""`; `WORESULT`/`WORESR` → 8 полів. **`WOACT` і `WOPAYR` — свідомо порожні заглушки** (релейник не може довести особу актора).

- **Guild Roster (альти, `GuildRosterAlts`):** `GRALT` → `{main,epoch,seq,n,name1..nameK}` (maxFields 24, `GUILD` broadcast або адресна відповідь `WHISPER`); `GRALTQ` → `""` (`GUILD` запит синхрону).
- **Guild Statics:** `STNEW`/`STUPD`/`STSYNC` передають знімок статика; `STDEL` — tombstone видалення; `STQ` — запит синхронізації; `STAPP` — приватна заявка учасника через `WHISPER` (з необов'язковим sidecar `STAPPILVL`), `STRESP` — приватне рішення РЛ через `WHISPER`; `STRELAY` — неперевірена кешована копія статика, яка не ретранслюється й не перезаписує авторитетний стан; `STFA`/`STFARELAY`/`STFAINV`/`STFAINVR` — анкети вільних агентів (з необов'язковим sidecar `STFAILVL`), їхня ретрансляція (із відновленням власної анкети для групи альтів автора) та приватні `WHISPER`-only запрошення й відповіді. Модуль також надає `InviteAll` для послідовного запрошення доступних онлайн-персонажів лише з основного `s.roster` (резервні заявки не включаються); перевіряються поточна група/рейд, права лідера/помічника, бойовий стан і ліміти API. Деталі payload формуються та перевіряються в `GuildStatics.lua`.

### Кодек

`GroupFinder.lua` експортує `_pack(fields)` і `_unpackFields(payload, maxFields)`:

- `_pack` — конкатенація `#value .. ':' .. value` для кожного поля.
- `_unpackFields` — відкидає `#payload > 2560`, довжину-префікс понад 4 цифри, і перевищення `maxFields`.
- **Кодек використовують не лише Group Finder:** `GuildEvents`, `Workshop*`, `WorkshopSync`. Зміна сигнатури `_pack`/`_unpackFields` ламає **всі** вони.
- Обмеження «≤ 4 цифри» означає, що будь-яке поле довжиною > 9999 символів зламає кодек. Тримай поля короткими.

### Версіонування

- **Протокол не має поля версії.** Немає ні в кадрі, ні в payload. Є лише per-record лічильники (`rev`, `version`, `requestSequence`), які версіонують **дані**, не протокол.
- Єдина версія «на дроті» — рядок версії аддона в `OKP^HERE^<version>` (валідація `^[%w%.%+%-]+$`, ≤ 48 символів), який зберігається як presence у реєстрі.
- Тому **сумісність між клієнтами різних версій не гарантована** — узгоджуй зміни форматів уручну. Нові поля додавай **тільки в кінець** payload, щоб старі клієнти хоч частково читали.

### Legacy / presence (не `GF2`)

`TEST^id^name^name`, `ACK^id^target^me`, `OKP^QUERY`, `OKP^HERE^<version>`, `OKP^GATE^<senderVersion>^<minSupported>` — розбираються через `strsplit("^")` (або `match` для `OKP^GATE^`). У стабільному `0.5.20` (`main`) активні `COMPATIBILITY_GATE_ENABLED = true`, `GATE_RECEIVER_ENABLED = true`, `GATE_PUBLISHER_ENABLED = true`, `MIN_SUPPORTED_VERSION = '0.5.16'`; статичний ingress guard використовує глобальний Gate floor `0.5.16` через `USE_GLOBAL_GATE_FLOOR = true`. У `alpha` production enforcement і publisher вимкнені (`COMPATIBILITY_GATE_ENABLED = false`, `GATE_PUBLISHER_ENABLED = false`, `MIN_SUPPORTED_VERSION = nil`, `PROTOCOL_ENFORCEMENT_ENABLED = false`, `USE_GLOBAL_GATE_FLOOR = false`); пасивний `GATE_RECEIVER_ENABLED = true` сам по собі не блокує клієнтів. Старі випуски `0.5.12–0.5.14` не застосовують отриману Gate-політику до свого UI.

### Ідентичність — найризикованіше місце

- **`Ambiguate` не використовується ніде.** `normalizeSender` повертає sender **без змін**.
- Приймачі порівнюють **сирий рядок sender** з owner/identity з payload: `sender ~= owner` у `ReceiveGroup`/`ReceiveJoin`/`ReceiveResponse` (`GroupFinder.lua`), `receiveEvent` (`GuildEvents.lua`), декодері замовлень (`WorkshopOrders.lua`), `Workshop.lua` тощо.
- На клієнті Forever `UnitName('player')` повертає **ім'я + прізвище**, а GUILD-sender несе обидва через пробіл. Тому `GroupFinderIntegration.playerIdentity` склеює `name .. " " .. surname`.
- **`PresenceKey`** додає `-<realm>` лише якщо в імені **немає** дефіса, і вирізає всі пробіли: `"Ivan"` → `"Ivan-Realm"`, `"Ivan Surname"` → `"IvanSurname-Realm"`. Це не те саме, що identity у Group Finder — **не змішуй ці дві форми**.
- Presence — **доказ встановлення в цій сесії, ніколи не доказ відсутності**. Скидається при зміні гільдії.
- Якщо чіпаєш ідентичність — перевір **усі** місця порівняння sender і `tests/test_integration.py` (там є тести на форж sender'а і близнюків з однаковим ім'ям).

### Команди транспорту

`/okr comm status` → `PrintStatus()` (українською: доступність API, префікс, обмеження, гільдія, черга, retry, `deduplicated`/`backpressure`, `sent`/`retried`/`dropped`/`invalid`).
`/okr comm test` → `SendTest()` — ставить `TEST^…` у чергу.

---

## 7. Group Finder

Файли: `GroupFinder.lua` (модель + кодек + LFG-probe), `GroupFinderIntegration.lua` (транспорт/синк), `GroupFinderUI.lua` (UI), `GroupFinderAPI.lua` (нативний API probe).

- **Авторитет власника:** `ReceiveGroup` приймає зміни **лише** якщо `sender == owner`. `ReceiveJoin` вимагає, щоб заявник був тим, ким назвався; `ReceiveResponse` приймає `sender == owner`.
- **`RESPONSE` несе лише `'reject'`** — рішення «прийнято» передається через сам знімок групи (змінений склад), а не окремим повідомленням. Не додавай `'accept'` у `RESPONSE`, не переробивши всю логіку.
- **`ReceiveGroup` сумісний з 12/13/14/15 полями** + `count` — нові поля додавай у кінець, старі формати мусять читатися.
- **ID групи містить `GetServerTime()`** — тому вік групи обмежений, а `reannounce` має кулдаун **300 с** (тестується на межах 299/300).
- **`requestVersions` — monotonic fence:** стара заявка/рішення не може перезаписати новішу. Тест `tests/test_group_replay.py` перевіряє, що fence переживає рестарт.
- Ліміти: `MAX_GROUPS = 100`, `GROUP_TTL = 3600`.
- Ролі беруться з `UnitGetAvailableRoles`/`C_LFGList.GetAvailableRoles` — **ніколи** з таблиці класів (`tests/test_class_roles.py` це фіксує).
- LFG-probe **read-only**: `C_LFGList`/`C_LFGInfo` лише читаються, `Search`/`CreateListing`/`UpdateListing` не викликаються.
- Періодичний `QUERY` (синк) + `RequestSync()`; `ClearProtocolState()` викликається при деактивації інтеграції.
- Автоматичне закриття при вході в підземелля: `GroupFinderIntegration.lua` на `PLAYER_ENTERING_WORLD`/`ZONE_CHANGED_NEW_AREA` перевіряє `IsInInstance()` (`inInstance == true and instanceType == 'party'`), одноразово закриває відкриті оголошення автора через `Finder:Cancel()` (зі збереженням 60-хв `IDLE_GROUP_TTL`, без повторного відкриття при зміні складу та з можливістю ручного `Finder:Reopen()`).
- **Дошка LFG («Шукають групу», §57):** `PublishLfg` (`LFGPUB`), `CancelLfg` (`LFGCAN`), `OnQuery`/`SyncStep` (`LFGSYNC` лише для власної активної анкети), `MAX_LFG_CARDS = 100`, `LFG_TTL = 3600`. `ReceiveLfg`/`ReceiveLfgCancel` авторитетні лише від власника (`sender == owner`) із монотонним `rev` і `lfgTombstones` для захисту від повторного відтворення. На початковому вході (`PLAYER_ENTERING_WORLD` з `isInitialLogin == true and not isReloadingUi`) збережена анкета очищується локально через tombstone і ставить `LFGCAN` у чергу; якщо постановка `LFGCAN` у чергу (`SendProtocol`) не вдалася під час `CancelLfg` або початкового очищення, `lfgCancelPending` зберігає ревізію в пам'яті та в `SavedVariables` (`storage.lfgCancelPending`) для відновлення після перезапуску й повторної спроби в `SyncStep()` до моменту постановки в чергу, після чого durable pending очищається (успіх `SendProtocol` означає постановку в чергу, а не гарантію доставки).


### Group Finder — каталог активностей і рівневі сповіщення

- `GroupFinderUI.lua` будує індекс `dungeonLevels` за ID активності та зберігає категорії окремо в `dungeonCategories[id][category]`. Це важливо для UBRS: каталог має рейдовий запис і legacy `dungeon`-сумісність, обидва з діапазоном `58–60`; діапазон застосовується лише коли категорія оголошення відповідає категорії запису каталогу.
- UBRS не показується у picker створення оголошення. Його ID лишається в каталозі для читання/сумісності та фільтрації вже наявних оголошень.
- Перед показом нового popup-сповіщення `groupMatchesOwnLevel(effectiveMin, effectiveMax)` перевіряє перетин рівня поточного персонажа або одного з персонажів, повернутих `GuildRosterAlts:GetOwnCharacters()`, з ефективним діапазоном групи. Поточний персонаж не рахується вдруге як алт. Якщо рівень поточного персонажа відсутній або некоректний, сповіщення з визначеним діапазоном відхиляється навіть за наявності альта відповідного рівня.
- Для каталожних підземель/рейдів ефективний діапазон — перетин діапазону оголошення з діапазоном активності. Для невідомої/кастомної активності зберігається фільтрація за межами самого оголошення.
- Регресійні тести: `tests/test_activity_picker.py` та `tests/test_group_alert_level_range.py` (включно з UBRS у `raid` і legacy `dungeon`, matching alt, invalid current level і виключенням self-match).

---

## 8. Guild Events (гільдійний календар)

`GuildEvents.lua` (3633 рядки).

- **Relay authority — головне правило.** Подію може змінювати **лише власник**. Релейні копії — **display-only**: вони не анонсують, не скасовують, не приймають заявки.
  - `canJoin = not e.relayed and …` — на релейну подію **не можна записатися**.
  - Релейне скасування **не** породжує сповіщення і збільшує `rejected_relay_cancelled`.
  - Новіша **пряма** копія завжди перемагає релейну, навіть якщо в релейної вищий `rev`.
  - Спроба видати себе за прямого sender'а → `invalid_payload`.
  - `tests/test_events_relay_authority.py` запускає перевірки relay authority безпосередньо через `__main__`.
- Зберігання: `DB.events.guildCalendarV1[key]` — `owned`, `observed`, `intents`, `sequence`, `cancelledSeen`, `relays`, `assistantSeen`.
- Асистенти подій: власник може призначати до 10 гільдійних гравців через `CEVAST` (`assistantRev` не змінює `e.rev`, wire-формат `CEVENT` лишається незмінним). Асистент може лише редагувати опис і модерувати заявки (`accepted`/`reserve`/`rejected`) **тільки коли власник онлайн** (перевіряється через гільдійний ростер). Запит надсилається як `CEVACT` із `requestID`; власник валідує `sender`, право асистента, rate-limit (10/10с) та дедуплікацію (`assistantSeen`, TTL 86400с, ліміт 500), після чого сам застосовує зміну та публікує `CEVENT`.
- Дедуп/anti-replay: монотонний `rev` на власника + виявлення еквівалентності повторним кодуванням і порівнянням payload; `cancelledSeen` — томбстоуни.
- Ліміти: **≤ 100 живих подій**; prune через **172800 с**; ≤ 100 учасників, ≤ 200 записів версій; title ≤ 100, description ≤ 400; `when` — у майбутньому і ≤ 1 рік; розмір 2–40.
- Ролі: `tank`/`healer`/`dps`/`flex`. Статуси: `pending`/`accepted`/`reserve`/`rejected`. Типи: `raid`/`dungeon`/`pvp`/`guild`.
- **Рольова здатність** кодується 3-бітним рядком `^[01][01][01]$` (`RoleCapabilityCode`). `UnitGroupRolesAssigned` **не використовується ніде** — не вводь його.
- Запрошення: `C_PartyInfo.InviteUnit`, `C_PartyInfo.ConvertToRaid`, під гейтами `UnitIsGroupLeader`/`UnitIsGroupAssistant` + `InCombatLockdown`. Памп 0,8 с в `OnUpdate`, перезапуск по `GROUP_ROSTER_UPDATE`. Пакет `raidInvites` спливає через 300 с.
- Каденс: `CEVQUERY` кожні 180 с, одна «брудна» подія на тік, релей пересилається поки `#comm.queue <= 8`.
- **Нагадування за 15 хв:** `checkEventReminders(serverNow, monoNow)` працює всередині наявного `runEventsTick()` (без нових таймерів і мережі, throttle `30` с, вікно `0 < e.when - serverNow <= 15 * 60`). Для учасників зі статусом `accepted`/`reserve` у нескасованій події один раз на `key .. ':' .. e.when` генерується локальна подія `GUILD_EVENTS_REMINDER`; ключ очищається під час prune застарілих подій (`172800` с). Обробник у `GroupFinderUI.lua` поважає `eventAlertsEnabled()`, виводить одне чат-повідомлення через `OldKraken:Print(...)` і викликає `showAlert(..., 'event', ..., true)` (`suppressChatFallback`), щоб `smartNotifications` не дублював чат через `logAlert()`; `event.when` перевіряється на `number`, `event.owner` — на непорожній рядок, `subtitle` збирається через `table.concat(..., ' · ')`.
- **Закриті івенти зі статика (§64):** `Events:Create(..., staticOnly, sourceStaticId)` повертає `true, key` (форма `f.submit` одразу ставить `selected = newKey`). Події з `OpenFromStatic` за замовчуванням мають `e.staticOnly = true` (прапорець `Закритий для статика` у `summaryBar`, реалізований через `UICheckButtonTemplate`). Ознака передається необов'язковим 7-м полем `'1'` у наявному `CEVMETA` (при `staticOnly ~= true` надсилається штатний 6-польовий пакет; `CEVENT`/`CVNEW` і `SCHEMA_VERSION` не змінюються). Поки `staticOnly == true`, `isAllowedInStaticEvent(e, name)` пропускає лише автора, асистентів і гравців у `e.people[name]` (як на клієнті в `Events:Signup`, так і на власнику в `CEVRSVP`). Локальний прапорець `e.staticOrigin` зберігається у `storage.owned` для відображення кнопки **`Відкрити донабір` / `Закрити для статика`** (`Events:SetStaticOnly(key, enabled)`).
- **Підтягування нових учасників зі статика (§67):** на власних подіях локально зберігається `e.sourceStaticId` (лише у `storage.owned`, відновлюється через `restoreMeta` тільки для `valid.owner == identity`, **не передається на wire**). Спільний хелпер `addRosterMembersToEvent(e, roster)` використовується і в `Events:Create`, і в `Events:AddMissingFromStatic(key, staticId)`: додає лише відсутніх учасників (`not e.people[name]`, зберігаючи наявні записи та `rejected`), основу — як `accepted` (overflow → `reserve`), резерв — як `reserve`, із лімітом `<= 100` учасників і payload `encode(e) <= 2560`. `Events:AddMissingFromStatic` зберігає `e.sourceStaticId` і `e.staticOrigin = true` через `save()` одразу після визначення належного статика (навіть при порожньому ростері чи `added == 0`), а `rev`, `dirty`, `metaDirty` і `fire()` оновлює лише коли `added > 0`. Для `staticOnly`-подій власника показано кнопку **`+ Із статика`** (`f.staticSyncBtn`) із меню вибору статика `OldKrakenEventsStaticSyncMenu` (`Events:GetStaticSyncCandidates(key)`), якщо РЛ має кілька статиків і подія ще не прив'язана.
- **Діагностика:** `/run OldKraken.GuildEvents:PrintRelayDiagnostics()` (є також `GetRelayDiagnostics()`).

---

## 9. Майстерня (Workshop)

П'ять файлів, **два з них без публічного API**:

| Файл | Роль | Експорт |
|---|---|---|
| `Workshop.lua` | довідник професій, `WKPROF`/`WKRELAY`/`WKQUERY` | `OldKraken.Workshop` |
| `WorkshopRecipes.lua` | індекс/пошук рецептів, `WRQUERY`/`WRBATCH`/`WRRESULT`/`WRLEARN`/`WRFORGET` | `OldKraken.WorkshopRecipes` |
| `WorkshopSync.lua` | версійовані знімки рецептів, `WRQ`/`WRIDX`/`WRGET`/`WRPAGE` | **нічого** |
| `WorkshopOrders.lua` | стан-машина замовлень, `WORDER`/`WOREQ`/`WOPAY`/`WORESULT`/`WOERROR`/`WOQUERY` | `OldKraken.WorkshopOrders` |
| `WorkshopDeliveries.lua` | пасивне спостереження трейду/пошти | **нічого** |

- **DB-скоуп:** усі чотири стани пишуть у `DB.workshop.guilds[realm\001guild]`; `recipeCatalog` — глобальний кеш.
- **Залежності (напрям):** `Workshop` → `WorkshopRecipes`/`WorkshopOrders`; `WorkshopOrders` → `Workshop`/`WorkshopRecipes`; `WorkshopSync` → `Communication`/кодек/`WorkshopRecipes`; `WorkshopDeliveries` → **лише** `WorkshopOrders:RecordExchange`. Не роби циклічних викликів на file scope.
- **`WorkshopDeliveries` — це хук трейду/пошти, а не модуль.** Він:
  - **ніколи не ініціює** трейд чи лист («Observe confirmed trade and mail transfers; never initiate a trade or mail action»);
  - хукає `SendMail`, `TakeInboxItem`, `TakeInboxMoney`, `AutoLootMailItem` через `hooksecurefunc`;
  - слухає 14 подій (`TRADE_*`, `UI_INFO_MESSAGE`, `UI_ERROR_MESSAGE`, `MAIL_*`, `PLAYER_LEAVING_WORLD`);
  - викликає `RecordExchange` **лише** на підтвердженому завершенні; не підтверджені поштові записи молодші 5 с переставляються в чергу як retryable;
  - **не створює `OldKraken.WorkshopDeliveries`** — не намагайся його «викликати».
- **Синк: лише прямі знімки.** `recipeDirectSnapshots[owner]` зберігає тільки те, що прийшло **безпосередньо** від власника; релейні копії живуть у `recipeSnapshotViews` з `relayed=true` і ніколи не перепромінюються як авторитетні. Наслідок: якщо власник офлайн — ніхто не може віддати його знімок.
- **Future-date fence:** `WRIDX` відкидає `rev > GetServerTime()*1000 + 600000` — клієнт з кривим годинником не публікує.
- **Індекс рецептів асинхронний:** `ensureRecipeIndex()` обробляє по 200 записів на `C_Timer.After`-слайс і стріляє `WORKSHOP_INDEX_CHANGED`. Результати обмежені 500 (5000 для `prof:<n>`). **Відфільтрований скан не вважається повним** — не трактуй результати пошуку як вичерпні.
- Ліміти: професії — decode 38 полів, ≤ 12 професій на запис; рецепти — 1000 власників, 5000 записів/власник, каталог ≤ 10000, `sendQueue` ≤ 100 (TTL `WRLEARN` 120 с / `WRFORGET` 600 с); замовлення — 100 своїх + 100 спостережуваних, 20 кандидатів/ack, `RELAY_LIMIT = 1000`, `RELAY_TTL = 2592000`; синк — 2000 індексів, 8 одночасних вхідних, 10 задач, 60 с per-sender rate, чанк ≤ 112 полів і ≤ 2300 байт.
- **`WOACT`/`WOPAYR` — свідомі no-op** (релейник не доведе особу). Не «дописуй» їм логіку.
- `orderActionRelays`/`orderPaymentRelays` **стираються на кожному `connect()`** — вони транзитні, не персистяться між релоадами.
- Каденс: `WOQUERY` кожні 180 с, `WRQ` кожні 600 с.
- **UI:** `Workshop:SetView('professions'|'recipes'|'orders'|'orderCreate')`, `Navigate`/`Back`/`Show`; `Workshop.navigationStack` і `Workshop.currentView` скидаються на `connect()`.

---

## 10. Ростер, Minimap, UIHub, ActivityCatalog

### UIHub

- `UIHub:RegisterPage(key, title, shortcut, create)` — реєстрація **на file scope**, порядок = порядок TOC.
- Сторінки: `pulse` (`GuildPulse.lua`), `roster` (`GuildRoster.lua`), `chat` (`GuildChat.lua`), `groups` (`GroupFinderUI.lua`), `events` (`GuildEvents.lua`), `workshop` (`Workshop.lua`), `statics` (`GuildStaticsUI.lua`), `settings` (`UIHub.lua`), `help` (`UIHub.lua`) — кожна реєструється викликом `UIHub:RegisterPage` на file scope свого файлу.
- Головне вікно: `OldKrakenHubFrame` 1140×680, у `UISpecialFrames` (закривається по Esc).
- Сторінки створюються **ліниво** (при першому показі). Бренд-марка 40×40, лінійка заголовка 900 px.

- **Discord гільдії (§59):** кнопка в нижній частині сайдбара показується лише за наявності ввімкненої конфігурації з непорожнім URL; клік відкриває діалог копіювання. Панель налаштувань у Settings видима лише ГМу. Конфігурація синхронізується через `GCFG`/`GCFGQ` у `Communication.lua` і зберігається в `DB.settings.guildDiscord[realm\\001guild]`; редагування та приймання конфігурації обмежені ГМом.
- **Святкове оформлення:** `Core.lua` визначає зимовий сезон (15.12–15.01), Геловін (18.10–02.11), День Незалежності України (22–26.08, крім `enUS`) та православний Великдень (±3 дні). `DB.settings.festiveDecor` керує **лише верхніми банерами UIHub**: `WinterSnow.tga`, `HalloweenWebs.tga` + `HalloweenGlow.tga`, `SpringBlossom.tga`, `IndependenceRibbon.tga`. Сезонні емблеми (`HalloweenKraken.tga`, `EasterKraken.tga`, `TridentBadge.tga`) та зимова шапка на емблемі (`SantaHat.tga`) завжди активні у відповідне свято незалежно від перемикача. Шапка на кнопці мінімапи показується лише під час `winter` і також не залежить від перемикача; в інші свята мінімапа не змінюється. UIHub, базова емблема поза сезонною заміною та кнопка мінімапи не зникають. Цей контракт не змінювати без прямого запиту власника. Для прев'ю доступна `/okr holiday [winter|halloween|independence|easter|off|auto]`.
- **Вітання з 60 рівнем (§16.7):** `checkLevel60Transition()` у `GuildRoster.lua` (`Roster:Load()`) фіксує лише перехід `prevLevel < 60 → 60` у поточній сесії (дедуплікація в `notifiedLevel60`, скидання при зміні гільдії, без мережі й міграцій БД). Виводить одне чат-повідомлення з `OldKraken.UIStyle.EmblemPath()`, збереженням двослівних імен (відрізається лише `-Realm`) та клас-кольором; керується `DB.settings.guildLevel60Alerts` (дефолт `true`).
- **Прозорість у русі:** `UIHub.lua` слухає `PLAYER_STARTED_MOVING` / `PLAYER_STOPPED_MOVING` (через `pcall`, без `OnUpdate`) і ставить `frame:SetAlpha(0.55)` під час руху (і повертає `1` при зупинці або `OnHide`). Наведення миші не скасовує прозорість, щоб вікно не блимало при кліках на ходу. Керується `DB.settings.fadeHubWhileMoving` (дефолт `true`).

### Guild Pulse (`GuildPulse.lua`, §60)

- Файл вантажиться відразу після `UIHub.lua` у `OldKraken.toc` і реєструє першу сторінку `pulse` з shortcut `00`.
- Модуль є read-only оглядом. Для даних використовує cached API `GroupFinder:GetPulseSummaryCached`, `GuildEvents:GetUpcomingCached`, `WorkshopOrders:GetOpenCountsCached`, `GuildStatics:ListStaticsCached`, `GuildRoster:GetOnlineMembersCached` / `GetStatistics` та `GuildRosterHistory:GetEntriesCached`.
- Перебудова виконується на `OnShow` і за внутрішніми подіями `GROUP_FINDER_CHANGED`, `GROUP_FINDER_OFFLINE_CHANGED`, `GUILD_EVENTS_CHANGED`, `GUILD_STATICS_CHANGED`, `ROSTER_ADDON_CHANGED`, `GUILD_ROSTER_ALTS_UPDATED`, `WORKSHOP_ORDERS_CHANGED`, лише коли сторінка видима.
- Не додає протокольних типів, addon-message викликів, таймерів, polling або SavedVariables.
- Тихий режим вмикається, коли немає груп/LFG, майбутніх подій і відкритих замовлень. У його онлайн-картці створюються 9 class chips (сітка 3×3) і до 8 рядків учасників; у блоці історії — до 6 останніх подій ростера без `invite` із часом (`formatHistoryTime`).
- Локальне прев'ю: `/okr pulse quiet` та `/okr pulse auto` (обробник команди в `GuildPulse:HandleCommand`, виклик маршрутизується через slash handler у `Core.lua`).

### Ростер (`GuildRoster.lua`)

- Фільтри: статус, клас, ранг, мін/макс рівень, наявність аддона (`addonFilter`), давність останнього входу (усі / понад 30 / 60 / 90 / 180 днів), пошук (ім'я, зона, ранг, нотатка), плюс експорт `BuildExportTSV` (`Експорт TSV`). Сортування: `name|level|class|rank|zone|lastOnline`; для `lastOnline` онлайн-персонажі першими, offline з даними за тривалістю, nil — унизу. Пороги фільтра приблизні, бо `GetGuildRosterLastOnline` повертає компоненти тривалості, а не абсолютну дату.
- **Сортування за локацією — регістронезалежне.**
- Addon-фільтр ростера **не персиститься**.
- У головному списку ростера кнопки «Оновити» **немає**; оновлення — через `/okr refresh`. Окрема кнопка оновлення є лише в попередженні підвкладки статистики, коли скан неповний.
- **Статистика ростера:** підвкладка після основного списку; `Roster:GetStatistics(scope)` рахує локально завантажений `rosterData` для всього ростера або онлайн-учасників. Три картки показують класи, діапазони рівнів і ранги; рядки відкривають ростер із тимчасовим відповідним фільтром. Агрегація виконується при відкритті/оновленні статистики; окремого мережевого протоколу чи SavedVariables для неї немає. Повний скан не показує статусний напис; неповний — показує попередження та доступне оновлення.
- Пулінг рядків: 500 членів → ≤ 21 рядок; події ростера коалесцуються; скан професій — чанки по 25.
- Це ж файл-хост команд `/okr` (див. §11).

### Minimap (`Minimap.lua`)

Кнопка аддона на мінікарті: за наявності `LibStub`, `LibDataBroker-1.1` і `LibDBIcon-1.0` (через `OptionalDeps` у `OldKraken.toc`) реєструється як LDB `launcher` у `DB.settings.minimap` (з міграцією `minimapAngle -> minimap.minimapPos` і відкладеним прикріпленням `groupIndicator` після `Show()` через `ensureLibDBIconButton()`). Якщо бібліотек немає або `Register` завершується помилкою, створюється власна кнопка-фолбек (`DB.settings.minimapAngle`).

### ActivityCatalog (`ActivityCatalog.lua`)

Єдине джерело істини для назв і арту підземель/рейдів/PvP-активностей.

- 36 підземель + порожній варіант; 4 рейди (`barrowdeeps`, `hyjalsummit`, `onyxia`, `ubrs`) + порожній варіант; 4 PvP-активності (`av`, `wsg`, `ab`, `wpvp`) + порожній варіант.
- `SetArtwork(texture, activity)`: рейди — з `Media/Raids/<Name>.tga`, PvP — з `Media/PvP/<Name>.tga`; решта — за fileID з fallback `7963779`. Для fileID ≥ 7000000 інший `SetTexCoord`.
- `validActivity` у `GuildEvents` **виводиться з каталогу** — додаючи активність, онови лише каталог + (за потреби) мапінг арту.

### ItemLinkLocale (`ItemLinkLocale.lua`)

Локальна локалізація видимих назв предметів у чат-посиланнях `|Hitem:...|h[Назва]|h` під мову клієнта (опція `DB.settings.localizeItemLinks`, за замовчуванням `true`).

- Реєструє фільтр ідемпотентно по кожній події через `ChatFrameUtil.AddMessageEventFilter` (з фолбеком на `ChatFrame_AddMessageEventFilter`) для 19 подій `CHAT_MSG_*` (включно з `CHAT_MSG_LOOT`), без затримування або повторного диспатчу повідомлень, без мережевої синхронізації та без `OnUpdate`/таймерів очікування.
- Працює лише з локального кешу: обмежений FIFO-кеш (`MAX_CACHE = 1024`) без негативного кешування; посилання з випадковим суфіксом (`f7 ~= 0`) у межах MVP залишаються без змін. Якщо предмет не в кеші, поточне повідомлення проходить без змін, а завантаження ініціюється дедупліковано через `C_Item.RequestLoadItemDataByID` (до `MAX_PENDING = 200`, негайне звільнення при помилці `pcall`, очищення по `GET_ITEM_INFO_RECEIVED` / `ITEM_DATA_LOAD_RESULT` або ліниве витіснення за `PENDING_TTL = 30` с).
- Пост-оновлення вже показаних рядків: некешовані ID з чат-повідомлень фіксуються в обмеженій черзі (`MAX_LATE = 200`, `LATE_TTL = 120` с). При успішній події завантаження (`success ~= false`) планується батч-оновлення (`C_Timer.After(0.25, ...)`), яке викликає `TransformMessages` для `ChatFrame1..NUM_CHAT_WINDOWS` у режимі `noRequest = true` (без повторних запитів до API). При `success == false` запис прибирається без проходу по історії.

---

## 11. Команди `/okr`

Реєструються **один раз** — у `GuildRoster.lua` (`SLASH_OLDKRAKEN1`, `SLASH_OLDKRAKEN2`, `SlashCmdList["OLDKRAKEN"]`). Жоден інший файл не реєструє `SLASH_*`.

```
SLASH_OLDKRAKEN1 = "/okr"        SLASH_OLDKRAKEN2 = "/oldkraken"
```

Команда спершу **lower-case**, тож матчинг регістронезалежний.

Порядок диспетчеризації:

1. `OldKraken.Communication:HandleCommand(command)` — `comm status`, `comm test`, `comm traffic [reset]`. Повертає `true` → вихід.
2. `OldKraken.GroupFinderAPI:HandleCommand(command)` — лише `group api`.
3. `OldKraken:HandlePerfCommand(command)` — `perf [on|off|reset|report]`.
4. `OldKraken:HandleHolidayCommand(command)` — `holiday [winter|halloween|independence|easter|off|auto]`.
5. Локальні підкоманди: `new`|`whatsnew`, `chat`, `chat clear`, `roster history`, `recipes`, `orders`, `workshop`|`craft`, `statics`|`static`, `events`|`calendar`, `alerts group|request|event|workshop`, `group status`, `group sync`, `group`|`groups`, `pulse quiet|auto`; `group api` обробляється окремим read-only probe.
6. Фолбеки: `refresh` → `Roster:RequestUpdate()`; **будь-яка невідома команда → відкриває ростер**.

**Немає help-виводу.** Невідома команда тихо відкриває ростер. Якщо додаєш підкоманду — вписуй її **перед** фолбеком `else` і пам'ятай, що `Communication` перевіряється першим (не називай підкоманду `comm …`, якщо не хочеш перехоплення).

---

## 12. Внутрішня шина подій

`OldKraken:On` / `OldKraken:Fire`. Події, які використовуються зараз:

```
GROUP_FINDER_CHANGED            GROUP_FINDER_NEW              GROUP_FINDER_NEW_REQUEST
GROUP_FINDER_APPLICATION_STATUS GROUP_FINDER_ALERT_SETTING    GROUP_FINDER_OFFLINE_CHANGED
GUILD_EVENTS_CHANGED            GUILD_EVENTS_NEW              GUILD_EVENTS_NEW_SIGNUP
GUILD_EVENTS_CANCELLED          GUILD_EVENTS_ALERT_SETTING    GUILD_STATICS_CHANGED
GUILD_STATICS_NEW_APP            ROSTER_ADDON_CHANGED          GUILD_ROSTER_ALTS_UPDATED
WORKSHOP_INDEX_CHANGED        WORKSHOP_ITEM_DATA_CHANGED    WORKSHOP_ORDER_NOTICE
WORKSHOP_PROFESSIONS_CHANGED    WORKSHOP_RECIPES_CHANGED      WORKSHOP_ALERT_SETTING
VERSION_STATUS_CHANGED          VERSION_SETTING_CHANGED       COMPATIBILITY_GATE_CHANGED
MINIMAP_BUTTON_SETTING          GAME_MENU_BUTTON_SETTING      ITEM_LINK_LOCALE_SETTING
COMMUNICATION_SEND_FAILED       COMM_WHISPER_DROPPED          INITIALIZED
```

Додаючи нову подію — використовуй наявний префікс модуля (`WORKSHOP_*`, `GUILD_EVENTS_*`, `GUILD_STATICS_*`, `GROUP_FINDER_*`) і, якщо подія змінює персистентний стан, стріляй її **після** запису в БД.

---

## 13. Guild Statics

Реалізація розділена між двома файлами, які завантажуються після модулів подій і майстерні в `OldKraken.toc`:

- `GuildStatics.lua` — модель даних і правила валідації статика, збереження в SavedVariables, формування/розбір мережевого знімка, roster та applications, рішення РЛ, видалення й tombstone.
- `GuildStaticsUI.lua` — сторінка `statics` у `UIHub`: список статиків, форма створення/редагування, деталі й ростер, подання та модерація заявок, Armory-посилання й анонс у гільдійний чат.

Основні обмеження моделі: до 100 статиків у локальному scope; розмір основного складу — 10/20/40 (резерв зберігається понад основну місткість у межах пакета 2560 B; writer guard `MAX_WRITER_ROSTER = 248`, decoder `_unpackFields(..., 1280)`); опис — до 180 байтів, нотатка заявки — до 150 байтів. Синхронізація використовує наявний `Communication` transport і codec з `GroupFinder`; окремий серверний сервіс не використовується. Tombstone TTL становить 7 днів, а повторна синхронізація має зберігати факт видалення в межах цього TTL.

Клієнт може відповісти на `STQ` кешованим безпосереднім знімком через `STRELAY`: отримувач позначає таку копію неперевіреною, не ретранслює її та не дозволяє їй перезаписати дані, отримані від автора. Прямий знімок автора має пріоритет незалежно від ревізії копії; локальний tombstone захищає від застарілої копії. Доставлення заявки лишається приватним через `STAPP`/`WHISPER`: якщо РЛ недоступний, клієнт зберігає заявку локально й повторює надсилання з того самого персонажа, коли обидва онлайн. Для передачі заявки, поки заявник офлайн, цей механізм не має спільного сховища.

**Ротація по босах для кастомних подій (§63 розширення):** адаптер поверх того самого локального планувальника `GuildStatics` без нового мережевого протоколу та без зміни `SCHEMA_VERSION`. Пресети зберігаються локально в `DB.events.guildCalendarV1[profile].rotations[key]` (поза `encode(e)`) і очищаються при `Events:Cancel(key)`. Кнопка **«Ротація»** у деталях події (`GuildEvents.lua`) та методи `Events:GetRotationTarget(key)` / `Events:OpenRotation(key)` доступні в MVP лише **власнику** активної (`not e.cancelled and not e.relayed`) події (без асистентів). `buildEventRotationTarget()` формує `roster` із `participantClasses()` для кольорів класів: `accepted` (без `attendance == 'maybe'`) → основа (`reserve = false`, у `EnsureDefaultRotation()` при `s.isEvent == true` нові `accepted` одразу заповнюють вільні слоти груп), `reserve` → лавка (`reserve = true`), `pending`/`rejected`/`maybe` автоматично не підтягуються (лише по факту інвайту в рейд через `SyncRotationFromRaid`). Мапінг ролей: `tank → T`, `healer → H`, `dps → D`, `flex → nil`. При `s.pruneUnlisted == true` відписані гравці одразу прибираються з груп, лавки й `roleOverrides` (окрім тих, хто зараз у живому рейді через `getCurrentRaidMemberSet()`). `GuildStaticsUI.lua` відкриває зовнішній target через `Statics:OpenRotationForTarget(target, returnPage)` (кнопка **`← Назад`** повертає у вкладку `events`), а меню вибору ролі `ensureRotationRoleMenu` має parent `UIParent`, страту `FULLSCREEN_DIALOG`, `frameLevel 150`, адаптивний `PanelFrame` і forward-оголошення `local makeLabel`. Швидкий доступ: `Statics:OpenSmartRotation(mode)` (команда `/okr rot [event|static]` / `/okr rotation [event|static]` у `GuildRoster.lua`) запам'ятовує останню відкриту живу ротацію (`SetLastRotationSource` / `GetLastRotationSource`, `OldKraken.DB.statics._lastRotation`), а без збереженої або після скасування робить fallback: власний статик → найближчий активний власний івент (`Events:GetNearestOwnedEventKey()`).

**Планувальник ротації по босах (§63):** локальна функція поверх `GuildStatics` без нового мережевого протоколу та без зміни `SCHEMA_VERSION`. Пресети зберігаються адитивно в полі `s.rotations` (групи до 5 учасників + `bench`; до `ROTATION_MAX_PRESETS = 20`; ручні оверрайди ролей для зовнішніх гравців і учасників статика без зміни `s.roster` — адитивно в `preset.roleOverrides`, клонуються у `cloneRotationPreset`). `GuildStatics.lua` реалізує `EnsureDefaultRotation`, `GetRotations`, `AddRotationPreset`, `DeleteRotationPreset`, `SwapRotationSlots`, `MoveRotationEntry`, `CountPlayerBenchPresets`, `GetRotationRoleCounts`, `GetAllowedRolesForClass`, `GetAllowedRotationRoles`, `SetRotationRoleOverride`, `CycleRotationRoleOverride`, `GetRotationMemberInfo` (fallback `classFile`: `s.roster` → `raidClassCache` / `GetRaidRosterInfo` → `UnitClass('player')` → `GetGuildRosterInfo`; авто-роль `'D'` для чистих DPS-класів `MAGE`/`ROGUE`/`HUNTER`/`WARLOCK`, для гібридів — `nil` / `?` до призначення; `CLASS_ALLOWED_ROLES` обмежує ролі за класом: `WARRIOR` `T/D`, `PRIEST` `H/D`, `PALADIN`/`DRUID`/`SHAMAN` `T/H/D`, pure-DPS `D`, невідомий клас `T/H/D`; невалідні збережені оверрайди ігноруються; `CycleRotationRoleOverride` пропускає базову роль `s.roster`, а `SetRotationRoleOverride` при виборі базової ролі чистить зайвий оверрайд), `SyncRotationFromRaid` (адитивний ідемпотентний merge нових гравців із живого рейду без дублікатів і без зміни `s.roster`), `FormatRotationDiscord` (ASCII-шорткоди `:shield:` / `:green_heart:` / `:crossed_swords:` / `:grey_question:`), `FormatRotationTSV` (стабільний мовонезалежний 4-колонковий режим для `A:D` при передачі `onlyPresetIdx`, або повний багатобосовий TSV; параметр `includeHeader=false` у попапі експорту прибирає рядок заголовка для вставки одразу в `A6`), `ImportRotationTSV` (автоматичний пропуск порожніх колонок босів, merge/append по імені для одиночного боса, резервний парсер для пробілів із WoW `EditBox`). `GuildStaticsUI.lua` додає `currentView = 'rotation'` (вхід із картки статика у `browse`, верхньої панелі `author` та команди `/okr rot` / `/okr rotation` у `GuildRoster.lua`), drag-and-drop через єдиний `ghost`-фрейм (із централізованим cleanup `stopRotationDrag()` на `OnDragStop`, `clearDynamic()` та `pageFrame.OnHide`) + клік-обмін + `ПКМ` на будь-якому слоті (якщо у класу > 1 ролі або є активний оверрайд) для відкриття компактного меню `buildFlatMenu` вибору дозволеної ролі та `Скинути роль`, округлий `UIStyle.PillBadge` стилю рейду на картці статика, іконки `RoleIcons.tga`, кольорові імена `coloredName()`, перетягуваний скрол-попап `Експорт / Імпорт` (`Discord`, `Таблиця (TSV)` без заголовка для `A6`, `Імпорт (TSV)` з автозакриттям, `SetTextInsets`, `SetCursorPosition(0)` і підсвіткою рамки `selEdge` у фокусі), автовисоту нижньої панелі `Export preview (Discord)` через `GetStringHeight()` та кнопки **`Застосувати`** (`CanApplyRotation`, `ApplyRotationPreset`, `IsApplyingRotation`, `CancelApplyRotation`) і **`+ Із рейду`** (`SyncRotationFromRaid`). `ApplyRotationPreset` виконує подієву перестановку живого рейду через `GetRaidRosterInfo` / `SetRaidSubgroup` (прохід 1 — вільні слоти) / `SwapRaidSubgroup` (прохід 2 — повні групи `5/5`, пріоритет взаємного обміну), автоматичне розміщення `preset.bench` із хвостових груп `G8 → G7 → ...` (не нижче `#preset.groups + 1`), гейти `IsInRaid`, `UnitIsGroupLeader`/`UnitIsGroupAssistant` і `not InCombatLockdown`, без постійного `OnUpdate` (`GROUP_ROSTER_UPDATE` + `PLAYER_REGEN_DISABLED`, таймаут `C_Timer.After(15)` і ліміт `45` кроків).

### Item Level у профілях і заявках (§58)

- На клієнті власника персонажа `GetAverageItemLevel()` читається під час публікації/оновлення Free Agent або подання заявки. Перевага надається другому поверненню API (equipped); перше (overall) використовується як fallback, якщо equipped невалідний. Значення нормалізується до додатного цілого; фонових сканувань немає.
- Базові формати сумісності не змінювалися: `STFA`/`STFARELAY` — 13 полів, `STAPP` — 9 полів. Item Level передається окремо необов'язковими sidecar-повідомленнями:
  - `STFAILVL` — guild broadcast, payload із 4 полів (`name, owner, rev, ilvl`). Приймач вимагає актуальний профіль із тією самою парою name/owner та revision, перевіряє належність відправника й tombstone; для relayed-профілю діє окрема перевірка relay-відправника.
  - `STAPPILVL` — адресний `WHISPER` до РЛ, payload із 4 полів (`appId, staticId, applicant, ilvl`). Приймач застосовує значення лише до відповідної pending-заявки від того самого відправника.
- `STAPPILVL` — `WHISPER`-only та має пріоритет 0; `STFAILVL` іде звичайним guild-маршрутом із пріоритетом 1. Sidecar не змінює базовий статус/ідентифікатор доставки заявки.
- UI: у картці Free Agent ilvl додається приглушеним inline-текстом після імені; у вхідній заявці — до рядка відвідуваності зі світлим кольоровим виділенням. Окремого ilvl-бейджа немає. Кнопка Armory має виразніший контур.


Деталі користувацького сценарію та розділення перевірок на двоклієнтні й польові наведені в `TESTING.md`. Автоматизовані тести підтверджують модель/протокольні інваріанти в симуляції, але не підтверджують реальну доставку addon messages, поведінку UI в build 71427 або роботу з повним рейдовим складом.

---

## 14. Тести й CI

### Локальний запуск

```bash
cd ~/Projects/old-kraken-alpha
for test in tests/test_*.py; do python "$test" || exit 1; done
```

- **98 файлів** `tests/test_*.py` у поточній гілці `alpha`.
- Рантайм: `lupa==2.8`, `from lupa.lua51 import LuaRuntime` — **Lua 5.1**.
- **Середовище Python:** рекомендований ізольований варіант — `.venv` з `lupa==2.8` (див. `TESTING.md`). Як альтернатива на поточній робочій машині `lupa 2.8` також встановлено в user-site `~/.local/lib/python3.14/site-packages/`; `lua`/`lua5.1`/`luac` у системі **немає**. Якщо агент запускає тести в ізольованій пісочниці без `.venv`, `~/.local` може бути недоступним (`ModuleNotFoundError: No module named 'lupa'`) — у такому разі цикл тестів треба запускати поза пісочницею (`BypassSandbox: true`).
- **Переважно автономні скрипти:** більшість тестів — прості скрипти з Lua-`assert` усередині `lua.execute('''…''')` (успіх = `print('PASS: …')`); окремі файли (наприклад, `tests/test_phase2_specs.py`) використовують стандартний `unittest` без pytest/conftest.
- Тести **не парсять TOC** — вантажать `*.lua` вручну в потрібному порядку. Тому **нових файлів у TOC недостатньо** — якщо файл має тестуватися, додай його в порядок завантаження у відповідному тесті.
- Перевірка синтаксису без `luac`: `lua.execute('assert(loadstring(...))', src)` — `tests/test_roster_invite.py` проганяє так **усі** `*.lua`.
- Двохклієнтна симуляція: `tests/test_two_clients.py` (два `LuaRuntime`, `flush(sender, recipients)`, `reload(client)` зі збереженням `OldKraken.DB`).

### Пастки

- `tests/test_events_relay_authority.py` виконує усі п’ять перевірок через `__main__`.
- Деякі тестові скрипти не виводять повідомлення у разі успіху; перевіряй код завершення.
- Частина тестів використовує `__main__`-раннер, інші виконуються на рівні модуля.
- Тести **не доводять** реальну сумісність з білдом 71427, реальну доставку GUILD-повідомлень, читання книги професій, захищені дії. Це прямо перелічено в розділі `TESTING.md` «Межі автоматизованих тестів» і в примітках до окремих сценаріїв.
- Щоб не смітити: запускай з `PYTHONDONTWRITEBYTECODE=1` / `python -B` (є `.gitignore` для `__pycache__`, але краще не створювати).

### CI

| Воркфлоу | Тригер | Що робить |
|---|---|---|
| `validate-pr.yml` | PR + push у `main`/`alpha` | Python 3.12, `lupa==2.8`, перевірка існування файлів з TOC через `awk`, потім цикл по `tests/test_*.py` |
| `package-alpha.yml` | лише manual (`workflow_dispatch`) | За запитом збирає інсталяційний ZIP для тих, кому потрібна alpha без Git; автоматично на push не запускається |
| `package-release.yml` | релізний | Те саме для релізу |

**`validate-pr.yml` і packaging-воркфлоу парсять TOC через `awk`** — файл, доданий у TOC і відсутній на диску, валить CI або пакування. Alpha ZIP не є частиною звичайного циклу інтеграції: власник оновлює локальну копію `alpha` через Git і розгортає її локальним deploy-скриптом. Ручне пакування залишається доступним для зовнішніх тестувальників або передачі ZIP без Git.

## 14. RaidCooldowns.lua (трекер кулдаунів рейду)

- Окремий легкий модуль (`OldKraken.RaidCooldowns`), підключений у `OldKraken.toc` одразу після `GuildStaticsUI.lua`. Без XML, зовнішніх бібліотек і `SCHEMA_VERSION` міграцій.
- Підписується на `OldKraken:On('INITIALIZED', ...)` для ініціалізації та `ROSTER_ADDON_CHANGED` для оновлення спеків.
- Через відсутність legacy CLEU API у WoW Forever `1.60.1` (`CombatLogGetCurrentEventInfo == nil`) і повернення `spellId` як `<secret number>` для чужих рейдових кастів (`raidN`), модуль поєднує:
  - **локальний трекінг + легкий `RCD`-синк через `Communication.lua`** (канал `RAID`/`PARTY`, пріоритет `0` у `PRIORITY`, payload `spellKey^cd`, 1 с dedup на `spellKey`): окремий `RegisterUnitEvent('UNIT_SPELLCAST_SUCCEEDED', 'player')` транслює власні КД гравця в рейд/паті навіть при схованій панелі;
  - **пасивний слухач `RegisterEvent('UNIT_SPELLCAST_SUCCEEDED')`** (лише коли `DB.settings.raidCooldowns.enabled == true` і не активний preview) із фільтрацією unit-токенів у Lua (`player`, `party1..4`, `raid1..40`) і захистом `isSecret()` (`issecretvalue` / `canaccessvalue`), щоб безпечно ігнорувати secret-значення без Lua-помилок.
- **Фільтр талантів під WoW Forever `1.60.1`:** базові спели (включно з `Innervate`) відображаються завжди; талант-залежні (`Power Infusion`: Disc 31, `Mana Tide Totem`: Resto 16, `Last Stand`: Prot 11) перевіряються для `player` через `IsPlayerSpell`/`C_SpellBook.IsSpellKnown`, для гільдійців — спершу за точним гільдійним синком `RCDK` (канал `RAID`/`PARTY`, пріоритет `1`, payload зі списку вивчених `talentTree`-ключів або `-`, 10 с тротлінг), далі `confirmedTalentKeys` і `Communication:GetRosterSpec(name)` (`points` по гілках) як fallback для старіших клієнтів. Для `player` фактичний відкат читається з `C_Spell.GetSpellCooldown()` (`0.05` с deferred read, `10..7200`, fallback на `def.cd`). Preview (`/okr cd test` / `test20`) ігнорує фільтр талантів.
- Тимчасовий preview (`/okr cd test` / `/okr cd test20`) **не змінює** постійний `cfg.enabled`, ігнорує реальні касти й автоматично очищається (разом із демо-таймерами) при переході в реальний рейд (`GROUP_ROSTER_UPDATE`) або виклику `Show()`/`Hide()`. Віджет створюється безіменним (`CreateFrame('Frame', nil, ...)`), щоб не додавати глобальних імен.
- Відстежує 13 базових КД (Druid: `Rebirth`, `Innervate`, `Tranquility`; Warrior: `Shield Wall`, `Last Stand`, `Challenging Shout`; Paladin: `Lay on Hands`, `Divine Shield`, `Blessing of Protection`, `Divine Intervention`; Shaman: `Mana Tide Totem`; Priest: `Power Infusion`; Warlock: `Soulstone`).
- Два режими відображення в одному перетягуваному віджеті: `compact` (панель іконок із лічильником готових + тултіп по одному ніку на рядок + активні смужки) та `columns` (до 3 колонок: `Сейви`, `Хіл / Мана`, `БР / Утиліті`; порожні колонки ховаються, ширина підлаштовується динамічно).
- Кнопки заголовка: шестерня (`IconGear.tga`, відкриває попап **`Фільтр КД`** праворуч із авто-фліпом ліворуч біля краю екрану, прозорістю `0.86`, перемикачем вигляду **`Іконки`** / **`3 колонки`**, чекбоксами біля кожного з 13 спелів за категоріями та кнопками **`Усі`** / **`Жодного`**), `Lock`/`Free` (блокування перетягування), збільшений `×` (закриття). Основна панель має `HIGH` frame strata, попап — `DIALOG`. Фільтр впливає лише на локальне відображення (`DB.settings.raidCooldowns.disabled`); власні касти все одно транслюються в `RCD`. Масштабування `0.75–1.35` (`Ctrl + колесо миші`).
- Opt-in автопоказ у рейді (`DB.settings.raidCooldowns.enabled`, за замовчуванням `false`) через блок **«Інтерфейс та інструменти»** на реорганізованій сторінці **Налаштування** (`UIHub.lua`: 3 панелі в лівій колонці — *Мова інтерфейсу*, *Сповіщення* із тултіпом на *Розумні сповіщення*, *Інтерфейс та інструменти* — без перекриття GM-блоку *Discord гільдії*).
- Команди: `/okr cd`, `/okr cd test`, `/okr cd test20`, `/okr cd reset`. `OnUpdate` активний лише коли панель показана і є активні таймери (throttle `0.25` с).

---

