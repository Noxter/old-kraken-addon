from pathlib import Path

from lupa.lua51 import LuaRuntime


ROOT = Path(__file__).resolve().parents[1]
CORE = (ROOT / "Core.lua").read_text(encoding="utf-8")
HUB = (ROOT / "UIHub.lua").read_text(encoding="utf-8")
MINIMAP = (ROOT / "Minimap.lua").read_text(encoding="utf-8")
LOCALE = (ROOT / "Locale.lua").read_text(encoding="utf-8")

# Execute production holiday-selection/accessory functions in Lua 5.1.
start = CORE.index("local VALID_HOLIDAYS =")
end = CORE.index("\\nlocal function addOutline", start)
lua = LuaRuntime(unpack_returned_tuples=True)
lua.execute("""
OldKraken = {
    name = 'OldKraken',
    UIStyle = {},
    DB = {settings = {language = 'ukUA', festiveDecor = true}},
}
holidayDate = {year = 2026, month = 12, day = 20}
function date() return holidayDate end
function time(value) return os.time(value) end
""")
lua.execute(CORE[start:end])
lua.execute("""
local style = OldKraken.UIStyle
assert(style.GetActiveHoliday() == 'winter')
assert(style.IsFestiveEnabled() == true)

local parent = {}
function parent:CreateTexture()
    return {
        SetSize = function(self, w, h) self.width, self.height = w, h end,
        SetPoint = function(self, ...) self.point = {...} end,
        SetTexture = function(self, path) self.texture = path end,
        SetShown = function(self, shown) self.shown = shown end,
    }
end

local hat = style.ApplySantaHat(parent, parent, 16, 6, 8)
assert(hat and hat.texture == 'Interface\\\\AddOns\\\\OldKraken\\\\Media\\\\SantaHat.tga')

-- The toggle disables only the top banner treatment. Seasonal emblems and hats remain.
OldKraken.DB.settings.festiveDecor = false
assert(style.IsFestiveEnabled() == false)
local hatWhenDisabled = style.ApplySantaHat(parent, parent, 16, 6, 8)
assert(hatWhenDisabled and hatWhenDisabled.texture == 'Interface\\\\AddOns\\\\OldKraken\\\\Media\\\\SantaHat.tga',
    'seasonal accessories must remain enabled when top decorations are disabled')

OldKraken.DB.settings.festiveDecor = true
holidayDate = {year = 2026, month = 10, day = 31}
assert(style.GetActiveHoliday() == 'halloween')
holidayDate = {year = 2026, month = 8, day = 24}
assert(style.GetActiveHoliday() == 'independence')
OldKraken.DB.settings.language = 'enUS'
assert(style.GetActiveHoliday() == nil, 'Independence Day theme is suppressed for enUS')
OldKraken.DB.settings.language = 'ukUA'
holidayDate = {year = 2026, month = 4, day = 12}
assert(style.GetActiveHoliday() == 'easter', 'Orthodox Easter date must be recognized')
holidayDate = {year = 2026, month = 4, day = 16}
assert(style.GetActiveHoliday() == nil, 'Easter theme must end outside its three-day window')
""")

# The toggle gates only the top banners; seasonal emblem/accessory visibility follows the holiday.
assert "local showAccessory = (holiday ~= nil)" in HUB
assert "if holiday == 'halloween' then" in HUB
assert "elseif holiday == 'easter' then" in HUB
assert "elseif holiday == 'independence' then" in HUB
assert "local showHatOverlay = (holiday == 'winter')" in HUB
assert "local cfg = enabled and holiday and HOLIDAY_BANNERS[holiday] or nil" in HUB
assert "style.EmblemPath()" in HUB
assert "local showHat = holiday == 'winter'" in MINIMAP
assert "OldKraken:On('FESTIVE_DECOR_SETTING', refreshFestiveHats)" in MINIMAP
assert "OldKraken:On('FESTIVE_DECOR_SETTING'" in HUB
assert "Показувати верхнє святкове оформлення: сніг, павутиння, гілки та стрічки." in LOCALE
assert "T('Показувати верхнє святкове оформлення: сніг, павутиння, гілки та стрічки.')" in HUB
assert "Show the festive top decorations: snow, webs, branches, and ribbons." in LOCALE

# Every seasonal texture must exist and be included in both installable ZIP workflows.
holiday_assets = (
    "WinterSnow.tga",
    "HalloweenKraken.tga",
    "HalloweenWebs.tga",
    "HalloweenGlow.tga",
    "EasterKraken.tga",
    "SpringBlossom.tga",
    "TridentBadge.tga",
    "IndependenceRibbon.tga",
)
for asset in holiday_assets:
    assert (ROOT / "Media" / asset).is_file(), f"missing holiday texture: {asset}"
    for workflow in ("package-alpha.yml", "package-release.yml"):
        package_script = (ROOT / ".github" / "workflows" / workflow).read_text(encoding="utf-8")
        assert asset in package_script, f"{workflow} must package {asset}"
