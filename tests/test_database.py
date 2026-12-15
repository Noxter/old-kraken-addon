from pathlib import Path
from lupa.lua51 import LuaRuntime

source = (Path(__file__).resolve().parents[1] / 'Database.lua').read_text(encoding='utf-8')
lua = LuaRuntime(unpack_returned_tuples=True)
lua.execute('OldKraken = {version="0.3.3"}; OldKrakenDB = {schemaVersion=1, roster={keep="roster"}, events={keep="event"}, settings={roster={search="тест"}}}')
lua.execute(source)
lua.execute('''
local db = OldKraken.Database.Initialize()
assert(db.schemaVersion == 7 and type(db.groupFinder) == 'table' and type(db.workshop) == 'table' and type(db.guildChat) == 'table' and type(db.roster.altLinks) == 'table' and type(db.roster.observations) == 'table' and type(db.statics) == 'table')
assert(db.settings.showMinimapButton == true)
assert(db.roster.keep == 'roster' and db.events.keep == 'event')
assert(db.settings.roster.search == 'тест')
OldKrakenDB = {schemaVersion=2, groupFinder={keep="finder"}}
db = OldKraken.Database.Initialize()
assert(db.schemaVersion == 7 and db.groupFinder.keep == 'finder' and type(db.workshop) == 'table' and type(db.guildChat) == 'table' and type(db.roster.altLinks) == 'table' and type(db.roster.observations) == 'table' and type(db.statics) == 'table')
OldKrakenDB = {schemaVersion=3, workshop={keep="ws"}}
db = OldKraken.Database.Initialize()
assert(db.schemaVersion == 7 and db.workshop.keep == 'ws' and type(db.guildChat) == 'table' and type(db.roster.altLinks) == 'table' and type(db.roster.observations) == 'table' and type(db.statics) == 'table')
OldKrakenDB = {schemaVersion=4, guildChat={keep="gc"}, roster={keep="r"}}
db = OldKraken.Database.Initialize()
assert(db.schemaVersion == 7 and db.guildChat.keep == 'gc' and db.roster.keep == 'r' and type(db.roster.altLinks) == 'table' and type(db.roster.observations) == 'table' and type(db.statics) == 'table')
OldKrakenDB = {schemaVersion=5, roster={altLinks={keep="alt"}}}
db = OldKraken.Database.Initialize()
assert(db.schemaVersion == 7 and db.roster.altLinks.keep == 'alt' and type(db.roster.observations) == 'table' and type(db.statics) == 'table')
OldKrakenDB = {schemaVersion=6, statics={keep="st"}, roster={altLinks={keep="alt6"}, history={keep="hist6"}}}
db = OldKraken.Database.Initialize()
assert(db.schemaVersion == 7 and db.statics.keep == 'st' and db.roster.altLinks.keep == 'alt6' and db.roster.history.keep == 'hist6' and type(db.roster.observations) == 'table')
OldKrakenDB = {schemaVersion=7, settings={roster={sort='lastOnline', ascending=false}}}
db = OldKraken.Database.Initialize()
assert(db.settings.roster.sort == 'lastOnline' and db.settings.roster.ascending == false)
OldKrakenDB = {schemaVersion=99, other='new'}
db = OldKraken.Database.Initialize()
assert(db.schemaVersion == 99 and db.other == 'new' and db.groupFinder == nil and db.workshop == nil and db.guildChat == nil and db.statics == nil and db.roster == nil)
''')
print('Database migration checks passed')
