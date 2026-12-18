from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CORE = (ROOT / "Core.lua").read_text(encoding="utf-8")
HUB = (ROOT / "UIHub.lua").read_text(encoding="utf-8")
MINIMAP = (ROOT / "Minimap.lua").read_text(encoding="utf-8")
LOCALE = (ROOT / "Locale.lua").read_text(encoding="utf-8")

# Disabling festive decor must remove only the seasonal treatment, never the base entry points.
assert "if holiday ~= 'winter' or not OldKraken.UIStyle.IsFestiveEnabled()" in CORE
assert "local showAccessory = (enabled == true and holiday ~= nil)" in HUB
assert "local showHatOverlay = (showAccessory and holiday == 'winter')" in HUB
assert "style.EmblemPath()" in HUB
assert "local showHat = enabled == true and holiday == 'winter'" in MINIMAP
assert "OldKraken:On('FESTIVE_DECOR_SETTING', refreshFestiveHats)" in MINIMAP
assert "OldKraken:On('FESTIVE_DECOR_SETTING'" in HUB
assert "Показувати сезонні емблеми та оформлення під час зимових, геловінських, великодніх і державних свят." in LOCALE
assert "Show seasonal emblems and decorations during winter, Halloween, Easter, and Ukrainian national holidays." in LOCALE
