# AGENTS.md — правила роботи з Old Kraken (гілка `alpha`)

Інструкції для AI-агентів (OpenCode, Codex, Copilot, Antigravity, Gemini CLI, Claude Code) у цьому репозиторії.
Файл **не дублює** `README.md` і `TESTING.md` — він фіксує те, що агент мусить знати, щоб не ламати аддон і не вигадувати API.

> **Орієнтир стану на 19.12.2026:** останні перевірені версії — `main` stable `0.5.18` та `alpha` `0.5.19-alpha.1`. Це довідковий знімок, а не прив'язка документації до конкретного коміту: версії перед роботою завжди звіряй із `OldKraken.toc` відповідної гілки. Не записуй сюди поточний HEAD `alpha` або останній результат CI — вони швидко застарівають; для поточного стану гілки дивись Git, для результатів перевірок — відповідні GitHub Actions runs. У `alpha` реалізовані §46, §57–60 та §61 (сортування рівнів у масовій зміні рангів), а також сезонне оформлення. Production enforcement у prerelease залишається у standby: `COMPATIBILITY_GATE_ENABLED=false`, `GATE_RECEIVER_ENABLED=true`, `GATE_PUBLISHER_ENABLED=false`, `MIN_SUPPORTED_VERSION=nil`; `PROTOCOL_ENFORCEMENT_ENABLED=false`, `USE_GLOBAL_GATE_FLOOR=false`, `MIN_PROTOCOL_VERSION=nil`. Деталі sidecar-протоколу §58 див. §13 `docs/ARCHITECTURE.md` та `docs/COMMUNICATION.md`. Не виводь версії зі старих handoff, беклогу чи попередніх розмов. `main` і `alpha` можуть мати різні стани й історію.
>
> **Посилання тут — на імена функцій, констант і розділів, а не на номери рядків.** Гілка `alpha` рухається швидко, тож номери рядків застарівають. Шукай за символом: `grep -rn "ReceiveGroup" --include="*.lua" .`

---

> **Обсяг:** це ядро жорстких правил. Детальні описи транспорту, модулів, команд і тестів винесено в `docs/ARCHITECTURE.md`; номери секцій там **ті самі**, тому посилання на кшталт «див. §11» лишаються чинними. Відкривай релевантну секцію перед роботою з відповідним кодом. Чисельний лічильник у §1 є історичним — перевіряй `wc -l`.

## 1. Що це і для чого

Аддон WoW на Lua для україномовної гільдії: стартовий огляд Guild Pulse, реєстр гільдії з історією змін складу, окремий гільдійний чат, Group Finder (пошук групи), гільдійний календар подій, «майстерня» (професії, рецепти, замовлення на крафт), а також екран «Що нового», довідка й сторінка налаштувань.

- **Цільовий клієнт:** WoW Forever `1.60.1 (71427)`, `## Interface: 16001`. Retail/Classic **не цільові** — не додавай гілки «для сумісності», якщо про це не просили.
- **Runtime:** **Lua 5.1**. Заборонено: `goto`, `continue`, побітові оператори (`&`, `|`, `<<`, `>>`, `~`), `//`, `table.pack`/`table.unpack` (тільки `unpack`), `#`-оператор на nil-таблицях, конструкції з 5.2+.
- Доступні хелпери WoW: `strsplit`, `strjoin`, `tinsert`, `tremove`, `wipe`, `format`, `pcall`, `C_Timer.After/NewTicker`, `GetTime`, `GetServerTime`, `hooksecurefunc`.
- **Без XML-розмітки UI** — весь UI будується кодом; єдиний XML — `Bindings.xml` із двома keybindings. **Без обов'язкових зовнішніх бібліотек** (допускається лише optional-інтеграція `LibDataBroker-1.1`/`LibDBIcon-1.0` через `OptionalDeps` і `pcall` із вбудованим fallback у `Minimap.lua`; `LibStub` у `OptionalDeps` не вказаний; без Ace3). **Без робочих маркерів `TODO`/`FIXME`/`XXX`/`HACK`** — заборонено додавати їх у код і документацію; обмеження описуй прозою в коментарях і документації.
- **Мова:** українська за замовчуванням, англійська через налаштування. Для нового тексту інтерфейсу додавай англійський відповідник у `Locale.lua`. Коментарі, ідентифікатори й назви функцій — англійською.
- **CurseForge:** https://www.curseforge.com/wow/addons/old-kraken

### Розмір коду

29 Lua-файлів у поточному `OldKraken.toc`. Найбільші за обсягом модулі: `GroupFinderUI.lua`, `WorkshopRecipes.lua`, `GuildEvents.lua`, `GuildRoster.lua`, `Communication.lua`, `Core.lua` та `WorkshopOrders.lua`. Не покладайся на фіксовані лічильники рядків — вони швидко застарівають.

---

## 2. Гілки репозиторію (перевіряй, де ти)

Репозиторій `https://github.com/Noxter/old-kraken-addon.git` використовує такі основні гілки:

| Гілка | Призначення |
|---|---|
| `alpha` | **актуальна розробка** (також може бути розгорнута в окремій робочій копії / worktree) |
| `main` | **релізна гілка** (версію перевіряй у її `OldKraken.toc`) |

### Актуальність документації та SHA

- Документація описує чинні контракти, правила й поведінку, а не стан репозиторію на одному глобальному SHA. **Не вимагай, щоб усі документи відповідали поточному HEAD `alpha`**, і не запускай повну синхронізацію документації лише через появу нового коміту.
- Оновлюй документ, коли змінилася саме поведінка, архітектура, інструкція, тестовий сценарій або інший факт, який цей документ описує. Якщо зміна коду не зачіпає його зміст, документ не потребує оновлення.
- Точний SHA обов'язковий там, де він потрібен для відтворюваності або походження результату: QA/тестові звіти, handoff конкретної задачі, записи про інтеграцію та історичні діагностичні нотатки. Історичні SHA й посилання на CI не переписуй під новий HEAD.
- Поточні версії бери з `OldKraken.toc` відповідної гілки. Поточний HEAD перевіряй безпосередньо в Git перед діями з гілкою, інтеграцією або запуском роботи агента від конкретної бази. Це операційна перевірка, а не вимога до актуальності всієї документації.
- Статусні нотатки в `AGENTS.md` — лише короткий орієнтир. Не використовуй їх як джерело істини для поточного SHA чи стану CI; не додавай туди мінливі SHA та результати кожного запуску.
- Це правило **не скасовує** SHA-тегування зібраних alpha-пакетів, перевірку актуального HEAD перед інтеграцією, перевірку `git status` перед роботою або збереження точних SHA в історичних звітах.

### Розбіжність `main` та `alpha` — не автоматична проблема

- `alpha` — гілка розробки, `main` — релізна гілка. Вони **не зобов'язані постійно мати однакову історію**.
- Сам факт, що `main` має коміти `ahead` відносно `alpha`, **не є дефектом, блокером або підставою для синхронізації**. Не трактуй лічильники `ahead/behind` як борг.
- Якщо `main` випереджає `alpha`, переглянь конкретні коміти й файли та визнач їхнє призначення. Релізні зміни, обслуговування GitHub/workflow або правила, які вже присутні в `alpha`, не потрібно переносити повторно.
- Перенось зміни з `main` в `alpha` лише коли встановлено конкретну потрібну для розробки відсутню зміну. Перед перенесенням перевір, чи вона вже не реалізована в `alpha` іншим комітом або еквівалентним правилом.
- Не роби merge, rebase, cherry-pick або іншу синхронізацію лише для вирівнювання історії. Такі операції потребують конкретної технічної причини та окремого дозволу власника.
- У звітах описуй фактичні відмінності за змістом. Якщо відсутні коміти не потрібні `alpha`, прямо зазначай: **синхронізація не потрібна**.


**Стандартний цикл інтеграції через GitHub Actions runner:** Agent 1 працює в окремій task-гілці від перевіреного актуального `alpha`; після явного погодження scope може комітити й пушити лише цю task-гілку. Agent 2 перевіряє фактичний diff, докази тестів і відповідність погодженому scope. Після окремого дозволу власника Agent 2 інтегрує зміни безпосередньо в `alpha`, без PR. Перед інтеграцією перевіряється актуальний SHA `alpha`; чужі коміти не перезаписуються. Після push у `alpha` запускається `validate-pr.yml`. **PR не створювати й не використовувати**; змінити це правило можна лише окремим явним рішенням власника. У цьому стандартному runner-процесі Agent 1 не пушить безпосередньо в `alpha` або `main`.

Якщо власник працює з Agent 1 напряму в IDE, це окремий канал роботи: не приписуй його дії GitHub Actions runner і оцінюй їх за прямими вказівками власника та фактичним diff. Незалежно від каналу, прямі зміни в `alpha` або `main` потребують явного дозволу власника.

**Перед початком роботи завжди:** перевіряй `git status -sb` + `git log --oneline -1` у поточній робочій копії. Не роби `git reset --hard`, `git checkout .`, `git stash` без підтвердження користувача.

---

## 3. Порядок завантаження (`OldKraken.toc`) — критично

`OldKraken.toc` вантажить файли **строго** в цьому порядку:

```
Database.lua          Locale.lua          Core.lua            UIHub.lua
GuildPulse.lua        Communication.lua     GuildRoster.lua     GuildRosterHistory.lua
GuildRosterAlts.lua   GuildRosterObservations.lua  GuildChat.lua  ActivityCatalog.lua
GroupFinder.lua       GroupFinderIntegration.lua   GroupFinderChat.lua
ItemLinkLocale.lua    GroupFinderUI.lua     GroupFinderAPI.lua
GuildEvents.lua       Workshop.lua          WorkshopRecipes.lua
WorkshopSync.lua      WorkshopOrders.lua    WorkshopDeliveries.lua
GuildStatics.lua      GuildStaticsUI.lua    Minimap.lua
ChatLayoutSwitcher.lua WhatsNew.lua
```

Наслідки, які не можна порушувати:

- **`OldKraken.DB` існує лише після `Database.Initialize()`**, який викликається з `Core.lua` на `ADDON_LOADED`. Кожен модуль у `connect()` **перевіряє `OldKraken.DB` на nil** і мовчки деактивується, якщо його немає. Не прибирай ці перевірки.
- Модулі, що реєструють обробники, роблять це **на file scope** (`RegisterHandler` одразу при завантаженні файлу). `Communication.lua` вантажиться **раніше** за всіх, хто реєструє обробники — тому зміна семантики `RegisterHandler` або `VALID_TYPES` зачіпає **усі** модулі.
- `WorkshopDeliveries.lua` на file scope робить `local orders = OldKraken.WorkshopOrders` → **мусить вантажитися після `WorkshopOrders.lua`**.
- `UIHub.lua` вантажиться **до** сторінок: кожна сторінка реєструється через `UIHub:RegisterPage(key, title, shortcut, create)` на file scope, і **порядок реєстрації = порядок вкладок**.
- `ActivityCatalog.lua` вантажиться до `GuildEvents.lua` і `GroupFinderUI.lua`, які читають його на file scope.
- `GuildRosterHistory.lua` вантажиться відразу після `GuildRoster.lua`; `GuildRosterAlts.lua` і `GuildRosterObservations.lua` — після історії; `GuildChat.lua` — після спостережень. `WhatsNew.lua` — останнім, після `ChatLayoutSwitcher.lua`.
- **Файли, які додаєш у `OldKraken.toc`, мають існувати** — CI (`validate-pr.yml`) і обидва packaging-воркфлоу парсять TOC через `awk` і падають, якщо файлу немає.

---

## 4. Конвенції коду

- **Простори імен:** один глобальний `OldKraken`. Кожен модуль — `OldKraken.X` (`OldKraken.GuildEvents`, `OldKraken.Workshop`, …). Локальні змінні модуля — `local X = {}` на початку файлу. Не створюй нових глобалів.
- **Події всередині аддона:** `OldKraken:On(name, fn)` / `OldKraken:Fire(name, ...)` (у `Core.lua`). Не використовуй `CreateFrame`+`OnEvent` для внутрішніх подій.
- **UI:** усі контроли — через `OldKraken.UIStyle`:
  - `UIStyle.Window(frame)`, `UIStyle.Button(...)`, `UIStyle.Input(...)`, `UIStyle.Dropdown(...)`, `UIStyle.Panel(...)`, `UIStyle.Colors`, `UIStyle.EmblemPath()`.
  - `UIStyle.Dropdown` вимагає **іменованого** фрейму (він реєструє його у `UIDropDownMenu_*`). Безымянний фрейм зламає дропдаун.
  - Палітра: фон `0.025,0.035,0.055`, панель `0.055,0.07,0.095`, золото `0.88,0.69,0.32`, primary button `0.20,0.31,0.56`, `selEdge` `0.478,0.541,0.980` (див. `UIStyle.Colors` у `Core.lua`).
- **Чат:** префікс інформації — `|cff2ec4b6Old Kraken|r:`, помилки — `|cffff5555`.
- **Медіа:** `UIStyle.EmblemPath()` та `ActivityCatalog.SetArtwork()` будують шляхи через `OldKraken.name`; однак `ActivityCatalog.roleIcons` містить жорстко заданий шлях `Interface\\AddOns\\OldKraken\\Media\\RoleIcons.tga`, тому перейменування теки аддона не підтримується повністю — зберігай назву `OldKraken`. Файли в `Media/`: `OldKrakenKraken.tga`, `OldKrakenEmblem.tga`, `IconDiscord.tga`, `SantaHat.tga`, `WinterSnow.tga`, `HalloweenKraken.tga`, `HalloweenWebs.tga`, `HalloweenGlow.tga`, `EasterKraken.tga`, `SpringBlossom.tga`, `TridentBadge.tga`, `IndependenceRibbon.tga`, `RoleSlot.tga`, `RoleIcons.tga`, `StatusOnline.tga`, `StatusOffline.tga`, `PillFill.tga`, `PillRing.tga`, `IconTrash.tga`, `IconGear.tga`, `Font.ttf`, `Media/Fonts/*.ttf`, `Media/Raids/*.tga`, `Media/Raids/CREDITS.txt` та `Media/PvP/*.tga`.
- **Стиль:** густий, компактний Lua — багато однорядкових `if ... then return end`. Тримайся наявного стилю файлу, який редагуєш, не «покращуй» форматування сусідніх рядків.
- **Помилки:** модулі здебільшого повертають `nil`/`false` **без повідомлення користувачу** (тиха відмова валідації). Діагностика — через `/okr comm status` і `/run`-хелпери, а не через UI-помилки.

---

## 5. SavedVariables і схема БД

`## SavedVariables: OldKrakenDB` — один глобальний SavedVariables, `OldKraken.DB` — живий хендл.

**`SCHEMA_VERSION = 7`** у `Database.lua`.

Міграції **адитивні й послідовні** (`schemaVersion < N`), виконуються в порядку 1 → 2 → 3 → 4 → 5 → 6 → 7:

| Порог | Що додає |
|---|---|
| `< 1` | `settings`, `roster`, `events` |
| `< 2` | `groupFinder` |
| `< 3` | `workshop` |
| `< 4` | `guildChat` |
| `< 5` | `roster.altLinks` та секції альтів |
| `< 6` | `statics` для постійних рейдових складів |
| `< 7` | `roster.observations` для локальних спостережень ростера |

Правила:
- **Ніколи не видаляй і не перейменовуй поля** в міграціях — «Schema migrations must preserve existing SavedVariables wherever possible». Додавай `EnsureTable` для нової секції + новий `schemaVersion`.
- Якщо `schemaVersion > SCHEMA_VERSION` (файл з новішого білда) — БД **не чіпається**, повертається як є. Не «нормалізуй» її.
- Після міграцій завжди `EnsureTable` для всіх секцій (включно з `db.settings.roster` і `db.guildChat`), `ApplyDefaults(db, DEFAULTS)`, `NormalizeRosterSettings`, `db.schemaVersion = SCHEMA_VERSION` і `db.version = OldKraken.version`.
- Додаючи секцію — онови **три** місця: `DEFAULTS`, міграційний `if schemaVersion < N`, і `EnsureTable` у хвості `Initialize()`. Плюс `tests/test_database.py` і `TESTING.md`.

### Простори імен (дані гільдії скомпільовані під realm+guild; `settings.*` глобальні)

| Дані | Ключ | Місце |
|---|---|---|
| Події | `realm..'\001'..guild..'\001'..name` (**на персонажа**) | `DB.events.guildCalendarV1[key]` |
| Майстерня (професії, рецепти, синк, замовлення) | `realm..'\001'..guild` (**спільний на гільдію**) | `DB.workshop.guilds[key]` |
| Глобальний кеш рецептів | — | `DB.workshop.recipeCatalog` |
| Group Finder | `realm..'\001'..guild..'\001'..name` | `DB.groupFinder[key]` |
| Гільдійський чат | `realm..'\001'..guild` (**спільний на гільдію**) | `DB.guildChat.guilds[key].entries` |
| Налаштування | — | `DB.settings.*` |

**Важливо:** `Workshop`, `WorkshopRecipes`, `WorkshopSync`, `WorkshopOrders` пишуть в **той самий** `workshop.guilds[key]` — це один спільний скоуп. Додаючи поле, використовуй унікальний префікс (наявні серед інших: `records`, `recipes`, `recipeTombstones`, `recipeSources`, `order*`, `pending*`, `orderDrafts`), щоб не зіткнутися.

### Ключі `DB.settings`

`roster` (`status` = `all|online|offline`, `sort` = `name|level|class|rank|zone`, `ascending` bool, `class`, `search`), `uiScale`, `language`, `smartNotifications`, `showMinimapButton`, `showGameMenuButton`, `localizeItemLinks`, `minimapAngle`, `minimap` (таблиця `LibDBIcon-1.0`: `minimapPos`, `hide`), `minimapPositionSynced`, `chatLayoutSwitcher`, `alertPositions`, `groupFinderNotifications`, `guildEventNotifications`, `workshopOrderAlerts`, `versionIndicator`, `versionChatNotifications`, `versionSessionNotified`, `whatsNewSeenVersion`, `festiveDecor`, `guildDiscord`, `compatibilityGates`, `_perfBootOnce`.

Для визначення `realm` у всіх модулях використовується `Database:GetRealmScope()`: `Database:IsValidRealm("")` залишається `false`, але штатний порожній `GetRealmName() == ""` на WoW Forever `1.60.1` резолвиться в явний scope `"Forever"` (якщо `GetNormalizedRealmName()` і `GetCVar("realmName")` теж не дають валідного значення).

`NormalizeRosterSettings` **жорстко** валідує `status`/`sort`/`ascending`/`class`/`search`. Додаєш новий ключ у `settings.roster` — додай і нормалізацію.

---

## Мапа повного довідника

- **§6 Транспорт** (`Communication.lua`) — кадр `GF2^KIND^ID^PART^COUNT^HEX`,
  payload ≤ 2560 B (80×32), закритий `VALID_TYPES`, обробники реєструються
  безпосередньо на file scope (без `pcall`), sender порівнюється сирим рядком
  (без `Ambiguate`).
- **§7 Group Finder** — авторитет власника, `RESPONSE` = reject-only,
  `MAX_GROUPS = 100`, ролі тільки з API, LFG-probe read-only.
- **§8 Guild Events** — релейні копії display-only, змінює лише власник,
  ≤ 100 живих подій.
- **§9 Майстерня** — спільний скоуп `workshop.guilds[realm\001guild]`,
  `WOACT`/`WOPAYR` — свідомі no-op,
  `WorkshopDeliveries` — пасивний хук.
- **§10 Ростер / Minimap / UIHub / ActivityCatalog** — підвкладка статистики ростера (класи/рівні/ранги, scope all/online, drilldown у список); незмінний контракт святкового оформлення: `DB.settings.festiveDecor` керує ЛИШЕ верхніми банерами UIHub (`WinterSnow.tga`, `HalloweenWebs.tga` + `HalloweenGlow.tga`, `SpringBlossom.tga`, `IndependenceRibbon.tga`). Сезонні емблеми (`HalloweenKraken.tga`, `EasterKraken.tga`, `TridentBadge.tga`) і зимова шапка на емблемі (`SantaHat.tga`) залишаються активними у відповідне свято незалежно від перемикача. Шапка на кнопці мінімапи показується лише взимку, також незалежно від перемикача; в інші свята мінімапа не змінюється. Не змінювати цей контракт без прямого запиту власника; у рев'ю перевіряти, що `festiveDecor` використовується лише для верхніх банерів. Фільтр останнього входу (понад 30/60/90/180 днів) і сортування lastOnline; сортування за локацією регістронезалежне, кнопки оновлення в основному списку немає (`/okr refresh`); сторінки UIHub (`roster`, `chat`, `groups`, `events`, `workshop`, `statics`, `settings`, `help`) створюються ліниво, `WhatsNew` — окреме вікно, catalog — єдине джерело назв і арту, `validActivity` виводиться з каталогу.
  (понад 30/60/90/180 днів) і сортування lastOnline; сортування за локацією
  регістронезалежне; у головному списку кнопки «Оновити» немає (`/okr refresh`), а підвкладка статистики показує оновлення лише за неповного скану; сторінки
  UIHub (`roster`, `chat`, `groups`, `events`, `workshop`, `statics`, `settings`, `help`)
  створюються ліниво, `WhatsNew` — окреме вікно, catalog — єдине джерело назв
  і арту, `validActivity` виводиться з каталогу.
- **§11 Команди `/okr`** — диспетчеризація: `Communication` → `GroupFinderAPI`
  → `HandlePerfCommand` → `HandleHolidayCommand` → локальні (`new`/`whatsnew`, `chat`, `chat clear`,
  `roster history`, `workshop …`, `statics`, `group status/sync`, `craft`, `group api`) → фолбек
  (невідома команда відкриває ростер).
- **§12 Шина подій** — `OldKraken:On` / `Fire`; подію, що змінює БД, стріляй
  після запису.
- **§13 Guild Statics** — модель і UI статиків; деталі в §13 `docs/ARCHITECTURE.md`.
- **§14 Тести й CI** — запуск
  `for test in tests/test_*.py; do python "$test" || exit 1; done`;
  Lupa 2.8 / Lua 5.1, без pytest, CI парсить TOC через `awk`.

## 14. Розбіжності документації з кодом

Ці місця **вже неправильні** — не орієнтуйся на них, і якщо редагуєш відповідний розділ, виправ:

| Де | Що каже | Факт |
|---|---|---|
| `Communication.lua`, коментар у `Encode` | «GF1 payloads…» | тег кадру `GF2` |

Еквівалентна примітка про `SendProtocol` = `true` → «поставлено в чергу», а не «доставлено», зараз міститься в `TESTING.md` (без назви функції). Тримай цю семантику.

`docs/EVENTS_EXTERNAL_STORAGE.md` — **пропозиція**, нічого не реалізовано (ні сервера, ні супутника, ні вебкалендаря). Не починай її реалізовувати без явного запиту; там є обов'язкові «перевірити на реальному клієнті» гейти.

---

## 15. Процес роботи

### Перед зміною

1. `git status -sb` + `git log --oneline -1` — переконайся, що не наступиш на чужу роботу.
2. Знайди **всі** місця використання API, який чіпаєш: `grep -rn "<Name>" --include="*.lua" .` — модулі щільно пов'язані, і кодек/`RegisterHandler`/`VALID_TYPES`/identity-порівняння зачіпають багато файлів одночасно.
3. Якщо додаєш поле в payload — перевір `maxFields` у відповідному `_unpackFields` і ліміт 2560 B.
4. Якщо додаєш секцію БД — онови `DEFAULTS`, міграцію, `EnsureTable`, `tests/test_database.py`, `TESTING.md`.
5. Якщо додаєш файл — допиши в `OldKraken.toc` у **правильне** місце (див. §3) і, за потреби, у порядок завантаження тестів.

### Після зміни

```bash
for test in tests/test_*.py; do python "$test" || exit 1; done
```

Усі релевантні автоматизовані тести мусять пройти. Ігрові перевірки виконуй цілеспрямовано, коли вони потрібні для діагностики або підтвердження конкретної технічної поведінки; не перетворюй повний Live QA, багатоклієнтні сценарії чи залучення додаткових тестувальників на обов'язковий релізний gate.

Для цього волонтерського проєкту немає окремого процесу формального приймального тестування. Після релізу функція вважається реалізованою та робочою, якщо немає відомих проблем. У changelog повідомляй про реалізовану функцію та заохочуй користувачів встановлювати її, пробувати й надсилати відгуки. Якщо надходить підтверджений звіт про несправність — заводь bug/fix або hotfix залежно від терміновості. Відсутність відгуків не є приводом тримати функцію в статусі очікування тестування.

У backlog не використовуй окремі статуси чи позначки на кшталт «перевірено в живому середовищі», «Live QA pending» або «очікує Live QA». Розрізняй стан розробки та факт випуску: «заплановано», «у роботі», «реалізовано в alpha», «випущено у версії», «відкладено», «неактуально». Не стверджуй, що виконано перевірку, якої фактично не було, але й не вимагай її як окремого етапу приймання.

### Чого не робити

- Agent 1 не комітить і не пушить, доки затверджена задача явно не дозволяє це; такий дозвіл стосується лише ізольованої task-гілки. Не пушити безпосередньо в `alpha` або `main`.
- Інтеграція в `alpha` виконується лише після незалежного review Agent 2 та окремого дозволу власника. Інтегруй безпосередньо в `alpha` зі збереженням історії та перевіркою CI після push. **Не створюй PR і не використовуй PR як етап workflow.** Відступ від цього правила можливий лише після окремої явної зміни політики власником.
- Не чіпати незакомічені зміни інших агентів (§2).
- Не додавай нові XML-файли (існує лише `Bindings.xml` для keybindings), зовнішні бібліотеки, нові глобали, `Ambiguate`, `UnitGroupRolesAssigned`.
- Не переписувати relay-authority правила «для спрощення» — вони навмисні (релейник не доведе особу).
- Не трактувати `WOACT`/`WOPAYR`-заглушки і `WorkshopDeliveries`-пасивність як баги.
- Не «виправляти» `README.md`/`TESTING.md` масово — виправляй точково, коли редагуєш відповідний розділ.

---

## 16. Performance Requirements (CPU / Lua 5.1)

Обов'язкові інженерні правила для всіх нових функцій, виправлень і рефакторингів:

- **Події та `OnUpdate`:** не залишай постійно активних `OnUpdate`-циклів на прихованих чи неактивних службових фреймах — приховуй саме службовий фрейм (`Hide()`) або знімай `OnUpdate` через `SetScript('OnUpdate', nil)`, коли роботи немає, і вмикай лише на час активного оновлення (не ховай UI-контейнери заради зупинки фонового циклу). `OnUpdate` або періодичний тікер допустимі лише за обґрунтованої потреби з чітким інтервалом і обмеженням роботи за тік.
- **Сканування та часті події:** уникай невиправданих повних пересканувань (`GetGuildRosterInfo`, каталоги, усі записи) у відповідь на часті події (`GROUP_ROSTER_UPDATE`, `SPELLS_CHANGED`, `GUILD_ROSTER_UPDATE`). Використовуй інкрементальне оновлення, якщо джерело даних дозволяє достовірно визначити змінений зріз (як `partyPeople`); якщо API не надає delta — об'єднуй повторні події через debounce/throttle, виконуй контрольоване сканування та роби early-exit, якщо стан не змінився.
- **Гарячі цикли й кеші:** не створюй анонімні замикання на кожну ітерацію (`pcall(function() ... end)`, `gsub` із callback) у гарячих шляхах — використовуй прямі виклики та попередньо побудовані lookup-таблиці або кеші з обмеженим розміром / TTL (і обов'язковим скиданням при зміні гільдії/скоупу).
- **Перевірка перед релізом:** будь-які зміни, чутливі до CPU, перевіряй у реальному клієнті WoW Forever через `/okr perf on` → активна гра → `/okr perf report` (порівнюючи `C_AddOnProfiler` та розбивку по мітках).

---

## 17. Network Efficiency (Guild Addon Communication)

Обов'язкові правила для всіх змін у протоколах і синхронізації:

- **Широкомовність `GUILD`:** канал `GUILD` доставляє кожен кадр усім онлайн-учасникам гільдії. Не додавай періодичних масових ретрансляцій або повних знімків без явної потреби, придушення дублів (`pendingTransmissions`, `relayDirty` / `WRIDX` suppression), TTL та відповідного контролю заповненості черги / backpressure (наприклад, резерв `ACTION_RESERVE = 256` при `MAX_QUEUE = 4096` для дій або локальний поріг на кшталт `#comm.queue <= 8` для фонових тікерів).
- **Раннє відсіювання та фільтрація:** перевіряй довжину, формат, валідність і `completed[key]` до `Decode()` і дорогого розбору payload; для адресованих повідомлень використовуй `Communication.part1Filters`, щоб відкидати чужі multipart-передачі на `part == 1` до збірки.
- **Асимптотика та ліміти:** тримай `O(1)` лічильники для обмежених кешів (`assemblies`, `completed`, `backups`, `indices`) і не перевищуй транспортні межі (240 B на wire-кадр, ≤ 2560 B payload, `MAX_QUEUE = 4096`, `ACTION_RESERVE = 256`).
- **Перевірка перед релізом:** зміни в мережевій логіці чи синхронізації перевіряй у грі через `/okr comm traffic reset` → сесія в гільдії → `/okr comm traffic` (оцінюючи окремо `txQ`/`rxH`, фрагменти, байти, `retries`, `rxDedup`, `filt`, `tail` та `drops`).

---

## 18. Економне використання токенів

- **Компактні відповіді:** повідомляй лише проблему, виконані дії, результат і важливі зауваження.
- **Без зайвих досліджень:** вивчай лише файли та модулі, необхідні для завдання.
- **Без дублювання:** посилайся на чинні `AGENTS.md` і документацію замість повторення правил.
- **Мінімальний scope:** не роби незапитаних рефакторингів і змін суміжних модулів.
- **Менше ітерацій:** якщо вимоги зрозумілі, виконуй завдання за один прохід.
- **Релевантні тести:** не запускай повторно незмінені перевірки без причини.
- **Компактні звіти:** не надавай покроковий журнал роботи. Показуй тільки підсумок, результати тестів і невирішені питання.
- **Збереження контексту:** фіксуй важливі рішення та результати у передбачених workflow-документах.
- **Якість понад економію:** не пропускай аналіз ризиків, перевірку WoW Forever 1.60.1 та необхідні тести.
