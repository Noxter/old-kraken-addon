import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tests"))

from test_guild_statics import make_env


def test_rotation_crud_and_swaps():
    lua = make_env(player_name='Leader')
    res = lua.eval("""
        (function()
            local s = OldKraken.GuildStatics
            local static = {
                id = 'st-rot-1',
                name = 'Опівнічники',
                rl = 'Leader',
                size = 20,
                roster = {
                    { name = 'Таркан Вітровій', classFile = 'WARRIOR', role = 'T' },
                    { name = 'Боріс Темнозорий', classFile = 'PRIEST', role = 'H' },
                    { name = 'Вітер Сивогрив', classFile = 'MAGE', role = 'D' },
                    { name = 'Тінь Нічнокрил', classFile = 'ROGUE', role = 'D' },
                    { name = 'Листя Зеленодуб', classFile = 'DRUID', role = 'H' },
                    { name = 'Кедр Дуболам', classFile = 'WARRIOR', role = 'T' },
                    { name = 'Норд Крижаний', classFile = 'MAGE', role = 'D', reserve = true },
                },
            }

            local list = s:EnsureDefaultRotation(static)
            assert(#list == 1, 'default preset created')
            assert(#list[1].groups == 4, '20-man should have 4 groups')
            assert(#list[1].groups[1] == 5, 'group 1 capped at 5')
            assert(#list[1].groups[2] == 1, '6th main member spills to group 2')
            assert(#list[1].bench == 1 and list[1].bench[1] == 'Норд Крижаний', 'reserve goes to bench')

            -- Cannot delete last preset
            local okDel, errDel = s:DeleteRotationPreset(static, 1)
            assert(okDel == false and errDel == 'last_preset', 'must keep at least 1 preset')

            -- Add second preset cloned from 1
            local p2, idx2 = s:AddRotationPreset(static, 'Магмадар', 1)
            assert(p2 ~= nil and idx2 == 2 and p2.name == 'Магмадар', 'preset added')

            -- Swap group 1 slot 3 with bench slot 1 on preset 2
            assert(s:SwapRotationSlots(static, 2, 'group', 1, 3, 'bench', -1, 1) == true, 'swap succeeds')
            assert(list[2].groups[1][3] == 'Норд Крижаний', 'bench player moved into group 1')
            assert(list[2].bench[1] == 'Вітер Сивогрив', 'group player moved to bench')
            -- Preset 1 must remain untouched
            assert(list[1].groups[1][3] == 'Вітер Сивогрив', 'clone isolation preserved')

            -- Fairness bench counts
            local bc1, tot1 = s:CountPlayerBenchPresets(static, 'Норд Крижаний')
            assert(bc1 == 1 and tot1 == 2, 'Nord on bench in 1/2 presets')
            local bc2, tot2 = s:CountPlayerBenchPresets(static, 'Вітер Сивогрив')
            assert(bc2 == 1 and tot2 == 2, 'Viter on bench in 1/2 presets')

            -- Move blocked when target group is full (5/5)
            assert(s:MoveRotationEntry(static, 2, 'group', 2, 1, 'group', 1) == false, 'cannot move into full group')
            -- Move allowed to group 2 (has 1/5)
            assert(s:MoveRotationEntry(static, 2, 'bench', -1, 1, 'group', 2) == true, 'move from bench to open group')
            assert(#list[2].groups[2] == 2 and #list[2].bench == 0, 'bench emptied into group 2')

            -- Role counts
            local counts = s:GetRotationRoleCounts(static, 2)
            assert(counts.T == 2 and counts.H == 2 and counts.D == 3, 'role counts match')

            -- Discord format keeps full two-part names
            local text = s:FormatRotationDiscord(static, 2)
            assert(text:find('Магмадар', 1, true), 'preset title in export')
            assert(text:find('Таркан Вітровій', 1, true), 'two-part name in export')

            -- TSV export includes header, role, class, all presets, and bench totals
            local tsv = s:FormatRotationTSV(static)
            assert(tsv:find('Гравець\\tРоль\\tКлас\\t', 1, true), 'TSV header present')
            assert(tsv:find('Магмадар', 1, true), 'TSV includes preset column')
            assert(tsv:find('Таркан Вітровій\\tТанк\\tWARRIOR\\tГ1\\tГ1\\t0/2', 1, true), 'TSV row for tank matches')
            assert(tsv:find('Вітер Сивогрив\\tDPS\\tMAGE\\tГ1\\tГ2\\t0/2', 1, true), 'TSV row for moved DPS matches')

            -- Delete preset 2
            assert(s:DeleteRotationPreset(static, 2) == true, 'delete succeeds')
            assert(#list == 1, 'one preset remains')
            return true
        end)()
    """)
    assert res is True


def test_tsv_import_roundtrip_and_compat():
    lua = make_env(player_name='Leader')
    res = lua.eval("""
        (function()
            local s = OldKraken.GuildStatics
            local static = {
                id = 'st-imp-1',
                name = 'Опівнічники',
                rl = 'Leader',
                size = 20,
                roster = {
                    { name = 'Таркан Вітровій', classFile = 'WARRIOR', role = 'T' },
                    { name = 'Боріс Темнозорий', classFile = 'PRIEST', role = 'H' },
                    { name = 'Норд Крижаний', classFile = 'MAGE', role = 'D', reserve = true },
                },
            }
            s:EnsureDefaultRotation(static)
            s:AddRotationPreset(static, 'The Wild King', 1)
            s:SwapRotationSlots(static, 2, 'group', 1, 2, 'bench', -1, 1)

            local exported = s:FormatRotationTSV(static)
            -- Wipe rotations and import back from exported TSV
            static.rotations = {}
            local ok, pCnt, uCnt = s:ImportRotationTSV(static, exported)
            assert(ok == true and pCnt == 2 and uCnt == 3, 'round-trip import succeeds')
            assert(static.rotations[2].name == 'The Wild King', 'preset name preserved')
            assert(static.rotations[2].groups[1][1] == 'Таркан Вітровій', 'tank stays in G1')
            assert(static.rotations[2].groups[1][2] == 'Норд Крижаний', 'swapped mage in G1')
            assert(static.rotations[2].bench[1] == 'Боріс Темнозорий', 'swapped priest on bench')

            -- Also accept Google Sheets paste with trailing formula columns + English G1/Bench
            local sheetPaste = 'Player\\tRole\\tClass\\tBandalar\\tNythus\\tЗапас (TSV)\\tВ основі\\tВсього запас\\n'
                .. 'Таркан Вітровій\\tTank\\tWARRIOR\\tG1\\tG2\\t0/2\\t2\\t0\\n'
                .. 'Норд Крижаний\\tDPS\\tMAGE\\tBench\\tG1\\t1/2\\t1\\t1'
            local ok2, pCnt2, uCnt2 = s:ImportRotationTSV(static, sheetPaste)
            assert(ok2 == true and pCnt2 == 2 and uCnt2 == 2, 'sheet paste with extra columns succeeds')
            assert(static.rotations[1].name == 'Bandalar' and static.rotations[2].name == 'Nythus', 'boss names parsed')
            assert(static.rotations[1].bench[1] == 'Норд Крижаний', 'Bench parsed')
            assert(static.rotations[2].groups[2][1] == 'Таркан Вітровій', 'G2 parsed')
            -- Skip completely empty boss columns (RL only fills 1st and 3rd boss)
            local partialPaste = 'Гравець\\tРоль\\tКлас\\tBoss1\\tBoss2Empty\\tBoss3\\tВ основі\\tВсього запас\\n'
                .. 'Таркан Вітровій\\tТанк\\tWARRIOR\\tГ1\\t\\tГ2\\t2\\t0\\n'
                .. 'Норд Крижаний\\tDPS\\tMAGE\\tЗапас\\t\\tГ1\\t1\\t1'
            local ok3, pCnt3, uCnt3 = s:ImportRotationTSV(static, partialPaste)
            assert(ok3 == true and pCnt3 == 2 and uCnt3 == 2, 'empty boss column must be skipped')
            assert(static.rotations[1].name == 'Boss1' and static.rotations[2].name == 'Boss3', 'only filled bosses imported')
            -- Single-boss TSV export produces exactly 4 columns (A:D for Матриця row 5)
            local singleTsv = s:FormatRotationTSV(static, 2)
            assert(singleTsv:find('Гравець\\tРоль\\tКлас\\tBoss3\\n', 1, true), 'single-boss header has exact 4 columns')
            assert(not singleTsv:find('Запас\\n', 1, true), 'no trailing Запас column in single-boss mode')

            -- Single-boss TSV import merges/appends without wiping existing Boss1/Boss3
            local addOne = 'Гравець\\tРоль\\tКлас\\tJed Runewatcher\\n'
                .. 'Таркан Вітровій\\tТанк\\tWARRIOR\\tГ1\\n'
                .. 'Норд Крижаний\\tDPS\\tMAGE\\tГ2'
            local ok4, pCnt4, uCnt4, idx4 = s:ImportRotationTSV(static, addOne)
            assert(ok4 == true and pCnt4 == 1 and uCnt4 == 2 and idx4 == 3, 'single boss appended cleanly')
            assert(#static.rotations == 3 and static.rotations[1].name == 'Boss1' and static.rotations[3].name == 'Jed Runewatcher', 'existing presets preserved')
            -- Also accept WoW EditBox space-collapsed paste (where WoW strips literal TABs into spaces)
            local spacePaste = 'Гравець Роль Клас Default roster\\n'
                .. 'Таркан Вітровій Танк WARRIOR Г1\\n'
                .. 'Боріс Темнозорий Лікар PRIEST Г1\\n'
                .. 'Астра Місячносяй Лікар PRIEST Запас'
            local ok5, pCnt5, uCnt5, idx5 = s:ImportRotationTSV(static, spacePaste)
            assert(ok5 == true and pCnt5 == 1 and uCnt5 == 3 and idx5 == 4, 'space-collapsed paste imported')
            assert(static.rotations[4].name == 'Default roster', 'space-collapsed boss name preserved')
            assert(#static.rotations[4].groups[1] == 2 and static.rotations[4].bench[1] == 'Астра Місячносяй', 'space-collapsed groups and bench parsed')
            return true
        end)()
    """)
    assert res is True


def test_demo_rotation_20_and_40():
    lua = make_env(player_name='DemoLeader')
    res = lua.eval("""
        (function()
            local s = OldKraken.GuildStatics
            local d20 = s:BuildDemoRotationStatic(20)
            assert(d20.size == 20 and #d20.roster == 24, 'demo 20+4 roster')
            assert(#d20.rotations == 4, 'demo 20 has 4 boss presets')
            assert(#d20.rotations[1].groups == 4, 'demo 20 has 4 groups')
            assert(#d20.rotations[1].bench == 4, 'demo 20 has 4 bench players')

            local d40 = s:BuildDemoRotationStatic(40)
            assert(d40.size == 40 and #d40.roster == 46, 'demo 40+6 roster')
            assert(#d40.rotations == 4, 'demo 40 has 4 boss presets')
            assert(#d40.rotations[1].groups == 8, 'demo 40 has 8 groups')
            assert(#d40.rotations[1].bench == 6, 'demo 40 has 6 bench players')

            -- Ensure SavedVariables were not polluted by demo mode
            local saved = s:ListStatics()
            assert(#saved == 0, 'demo must not mutate SavedVariables')
            return true
        end)()
    """)
    assert res is True


def test_save_static_preserves_rotations():
    lua = make_env(player_name='Leader')
    res = lua.eval("""
        (function()
            local s = OldKraken.GuildStatics
            local created, err = s:SaveStatic({
                name = 'Нічний рейд',
                size = 20,
                style = 'progress',
                loot = 'MS > OS',
                days = { 'Ср', 'Пт' },
                timeStart = '20:00',
                timeEnd = '23:00',
                open = true,
                needs = { T = 2, H = 4, D = 14 },
                desc = 'Тест збереження ротацій',
                roster = {
                    { name = 'Таркан Вітровій', classFile = 'WARRIOR', role = 'T' },
                },
            })
            assert(created ~= nil, 'SaveStatic create failed: ' .. tostring(err))
            s:EnsureDefaultRotation(created.id)
            local p2 = s:AddRotationPreset(created.id, 'Chillhowl', 1)
            assert(p2 ~= nil, 'preset Chillhowl added')

            -- Edit and save static metadata; rotations must survive intact
            local updated, err2 = s:SaveStatic({
                id = created.id,
                name = 'Нічний рейд (оновлений)',
                size = 20,
                style = 'progress',
                loot = 'SR',
                days = { 'Ср', 'Пт' },
                timeStart = '21:00',
                timeEnd = '23:30',
                open = true,
                needs = { T = 2, H = 4, D = 14 },
                desc = 'Новий опис',
            })
            assert(updated ~= nil, 'SaveStatic update failed: ' .. tostring(err2))
            local rots = s:GetRotations(created.id)
            assert(#rots == 2, 'both rotation presets must survive SaveStatic')
            assert(rots[2].name == 'Chillhowl', 'preset name must survive SaveStatic')
            return true
        end)()
    """)
    assert res is True


def test_rotation_ui_syntax_and_wiring():
    ui_src = (ROOT / "GuildStaticsUI.lua").read_text(encoding="utf-8")
    locale_src = (ROOT / "Locale.lua").read_text(encoding="utf-8")
    assert "currentView == 'rotation'" in ui_src, "refreshUI must dispatch rotation view"
    assert "renderRotation()" in ui_src, "renderRotation must be called"
    assert "local function stopRotationDrag()" in ui_src, "centralized stopRotationDrag helper required"
    assert ui_src.count("stopRotationDrag()") >= 4, "stopRotationDrag must be defined and called from clearDynamic, OnDragStop, and OnHide"
    assert "rotationGhostFrame:SetScript('OnUpdate', nil)" in ui_src, "drag ghost OnUpdate must stop via stopRotationDrag"
    assert '["Демо"] = "Demo"' in locale_src, "Locale.lua must translate 'Демо'"
    assert "rotationTopBtn:SetText(T('Ротація'))" in ui_src, "author top bar must expose Rotation button"
    assert "rotCardBtn:SetText(T('Ротація'))" in ui_src, "owner browse card must expose Rotation button"
    assert "function Statics:OpenRotation(" in ui_src, "OpenRotation helper must exist"
    roster_src = (ROOT / "GuildRoster.lua").read_text(encoding="utf-8")
    assert "command == 'rot' or command == 'rotation'" in roster_src, "/okr rot slash command must be wired"


if __name__ == "__main__":
    test_rotation_crud_and_swaps()
    test_tsv_import_roundtrip_and_compat()
    test_demo_rotation_20_and_40()
    test_save_static_preserves_rotations()
    test_rotation_ui_syntax_and_wiring()
    print("Statics boss rotation MVP checks passed")
