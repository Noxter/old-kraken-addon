OldKraken = OldKraken or {}

local Database = {}
OldKraken.Database = Database

local SCHEMA_VERSION = 7

local function EnsureTable(parent, key)
    if type(parent[key]) ~= "table" then
        parent[key] = {}
    end
    return parent[key]
end

local function ApplyDefaults(target, defaults)
    for key, value in pairs(defaults) do
        if target[key] == nil then
            if type(value) == "table" then
                target[key] = {}
                ApplyDefaults(target[key], value)
            else
                target[key] = value
            end
        elseif type(value) == "table" and type(target[key]) == "table" then
            ApplyDefaults(target[key], value)
        end
    end
end

local DEFAULTS = {
    settings = {
        uiScale = 1,
        language = 'ukUA',
        smartNotifications = true,
        guildLevel60Alerts = true,
        fadeHubWhileMoving = true,
        showMinimapButton = true,
        showGameMenuButton = true,
        localizeItemLinks = true,
        minimap = {},
        versionIndicator = true,
        versionChatNotifications = true,
        festiveDecor = true,
        guildDiscord = {},
        roster = {
            status = "all",
            sort = "level",
            ascending = true,
            class = "ALL",
            search = "",
        },
    },
    roster = {
        altLinks = {},
        observations = {},
    },
    events = {},
    groupFinder = {},
    workshop = {},
    guildChat = {},
    statics = {},
}

local function NormalizeRosterSettings(settings)
    if settings.status ~= "all"
        and settings.status ~= "online"
        and settings.status ~= "offline" then
        settings.status = "all"
    end

    if settings.sort ~= "name"
        and settings.sort ~= "level"
        and settings.sort ~= "class"
        and settings.sort ~= "rank"
        and settings.sort ~= "zone"
        and settings.sort ~= "lastOnline" then
        settings.sort = "level"
    end

    if type(settings.ascending) ~= "boolean" then
        settings.ascending = true
    end

    if type(settings.class) ~= "string" or settings.class == "" then
        settings.class = "ALL"
    end

    if type(settings.search) ~= "string" then
        settings.search = ""
    end
end

function Database.Initialize()
    if type(OldKrakenDB) ~= "table" then
        OldKrakenDB = {}
    end

    local db = OldKrakenDB
    local schemaVersion = tonumber(db.schemaVersion) or 0

    if schemaVersion > SCHEMA_VERSION then
        OldKraken.DB = db
        return db
    end

    -- Schema migrations must preserve existing SavedVariables wherever possible.
    if schemaVersion < 1 then
        EnsureTable(db, "settings")
        EnsureTable(db, "roster")
        EnsureTable(db, "events")
        db.schemaVersion = 1
    end

    if schemaVersion < 2 then
        EnsureTable(db, "groupFinder")
        db.schemaVersion = 2
    end

    if schemaVersion < 3 then
        EnsureTable(db, "workshop")
        db.schemaVersion = 3
    end

    if schemaVersion < 4 then
        EnsureTable(db, "guildChat")
        db.schemaVersion = 4
    end

    if schemaVersion < 5 then
        EnsureTable(db, "roster")
        EnsureTable(db.roster, "altLinks")
        db.schemaVersion = 5
    end

    if schemaVersion < 6 then
        EnsureTable(db, "statics")
        db.schemaVersion = 6
    end

    if schemaVersion < 7 then
        EnsureTable(db, "roster")
        EnsureTable(db.roster, "observations")
        db.schemaVersion = 7
    end

    EnsureTable(db, "settings")
    EnsureTable(db.settings, "roster")
    EnsureTable(db, "roster")
    EnsureTable(db.roster, "altLinks")
    EnsureTable(db.roster, "observations")
    EnsureTable(db, "events")
    EnsureTable(db, "groupFinder")
    EnsureTable(db, "workshop")
    EnsureTable(db, "guildChat")
    EnsureTable(db, "statics")
    ApplyDefaults(db, DEFAULTS)
    NormalizeRosterSettings(db.settings.roster)

    db.schemaVersion = SCHEMA_VERSION
    db.version = OldKraken.version

    OldKraken.DB = db
    return db
end

local function IsValidText(value, low, high)
    if type(issecretvalue) == "function" and issecretvalue(value) then
        return false
    end
    return type(value) == "string" and #value >= low and #value <= high and not value:find("[%z\1-\31\127]")
end

function Database.IsValidRealm(selfOrRealm, maybeRealm)
    local realm = selfOrRealm == Database and maybeRealm or selfOrRealm
    return IsValidText(realm, 1, 128)
end

function Database.GetRealmScope()
    local realm = type(GetRealmName) == "function" and GetRealmName() or nil
    if Database.IsValidRealm(realm) then
        return realm
    end
    if type(issecretvalue) == "function" and issecretvalue(realm) then
        return nil
    end
    if realm == "" then
        local norm = type(GetNormalizedRealmName) == "function" and GetNormalizedRealmName() or nil
        if Database.IsValidRealm(norm) then
            return norm
        end
        local cvar = type(GetCVar) == "function" and GetCVar("realmName") or nil
        if Database.IsValidRealm(cvar) then
            return cvar
        end
        return "Forever"
    end
    return nil
end
