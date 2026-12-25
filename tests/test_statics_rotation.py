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


def test_apply_rotation_preset_moves_swaps_and_gates():
    lua = make_env(player_name='Leader')
    res = lua.eval("""
        (function()
            local s = OldKraken.GuildStatics
            local static = {
                id = 'st-apply-1',
                name = 'Apply Raid',
                rl = 'Leader',
                size = 10,
                roster = {
                    { name = 'A1', classFile = 'WARRIOR', role = 'T' },
                    { name = 'A2', classFile = 'WARRIOR', role = 'T' },
                    { name = 'A3', classFile = 'PRIEST', role = 'H' },
                    { name = 'A4', classFile = 'MAGE', role = 'D' },
                    { name = 'A5', classFile = 'ROGUE', role = 'D' },
                    { name = 'B1', classFile = 'WARLOCK', role = 'D' },
                    { name = 'B2', classFile = 'HUNTER', role = 'D' },
                    { name = 'MissingGuy', classFile = 'DRUID', role = 'H' },
                },
                rotations = {
                    {
                        id = 'r1',
                        name = 'Boss 1',
                        groups = {
                            { 'A1', 'A2', 'A3', 'A4', 'A5' },
                            { 'B1', 'B2', 'MissingGuy', '', '' },
                        },
                        bench = {},
                    },
                },
            }

            -- 1. Gate: no API
            local ok, reason = s:CanApplyRotation()
            assert(ok == false and reason == 'no_api', 'expected no_api, got ' .. tostring(reason))

            -- Mock WoW raid APIs & event frame
            local raid = {
                { name = 'A1', subgroup = 1 },
                { name = 'A2', subgroup = 1 },
                { name = 'A3', subgroup = 1 },
                { name = 'A4', subgroup = 1 },
                { name = 'B1', subgroup = 1 }, -- misplaced into full G1
                { name = 'A5', subgroup = 2 }, -- misplaced into G2
                { name = 'B2', subgroup = 2 },
                { name = 'Extra', subgroup = 2 }, -- unlisted / bench player
            }
            local inRaid, isLeader, inCombat = false, true, false
            local frames = {}
            CreateFrame = function()
                local f = { scripts = {}, events = {} }
                function f:Hide() self.hidden = true end
                function f:Show() self.hidden = false end
                function f:RegisterEvent(ev) self.events[ev] = true end
                function f:UnregisterAllEvents() self.events = {} end
                function f:SetScript(k, fn) self.scripts[k] = fn end
                frames[#frames + 1] = f
                return f
            end
            IsInRaid = function() return inRaid end
            GetNumGroupMembers = function() return #raid end
            UnitIsGroupLeader = function() return isLeader end
            UnitIsGroupAssistant = function() return false end
            InCombatLockdown = function() return inCombat end
            GetRaidRosterInfo = function(i)
                local e = raid[i]
                if not e then return nil end
                return e.name, 0, e.subgroup
            end
            local moves = {}
            local function fireRosterUpdate()
                for _, f in ipairs(frames) do
                    if f.events['GROUP_ROSTER_UPDATE'] and f.scripts['OnEvent'] then
                        f.scripts['OnEvent'](f, 'GROUP_ROSTER_UPDATE')
                    end
                end
            end
            SetRaidSubgroup = function(idx, sg)
                moves[#moves + 1] = 'set:' .. raid[idx].name .. '->' .. sg
                raid[idx].subgroup = sg
            end
            SwapRaidSubgroup = function(i1, i2)
                moves[#moves + 1] = 'swap:' .. raid[i1].name .. '<->' .. raid[i2].name
                local tmp = raid[i1].subgroup
                raid[i1].subgroup = raid[i2].subgroup
                raid[i2].subgroup = tmp
            end

            -- 2. Gate: not_in_raid
            ok, reason = s:ApplyRotationPreset(static, 1)
            assert(ok == false and reason == 'not_in_raid', 'expected not_in_raid')

            -- 3. Gate: no_permission
            inRaid = true; isLeader = false
            ok, reason = s:ApplyRotationPreset(static, 1)
            assert(ok == false and reason == 'no_permission', 'expected no_permission')

            -- 4. Gate: combat
            isLeader = true; inCombat = true
            ok, reason = s:ApplyRotationPreset(static, 1)
            assert(ok == false and reason == 'combat', 'expected combat')

            -- 5. Real apply: B1 (G1) -> open G2, then A5 (G2) -> open G1
            inCombat = false
            local doneReason, doneJob
            ok, info = s:ApplyRotationPreset(static, 1, function(r, j)
                doneReason, doneJob = r, j
            end)
            assert(ok == true and info.started == true, 'apply job should start')
            assert(#info.missing == 1 and info.missing[1] == 'MissingGuy', 'missing player must be reported')
            for _ = 1, 10 do
                if not s:IsApplyingRotation() then break end
                fireRosterUpdate()
            end
            assert(doneReason == 'done', 'expected done, got ' .. tostring(doneReason))
            assert(doneJob.movesDone == 2, 'expected 2 direct moves, got ' .. tostring(doneJob.movesDone))
            assert(raid[5].name == 'B1' and raid[5].subgroup == 2, 'B1 must end up in G2')
            assert(raid[6].name == 'A5' and raid[6].subgroup == 1, 'A5 must end up in G1')
            assert(raid[8].name == 'Extra' and raid[8].subgroup == 2, 'Extra bench player must remain in raid')

            -- 5b. Full both groups (5/5 each): must perform 1 mutual SwapRaidSubgroup
            local fullStatic = {
                id = 'st-apply-full',
                name = 'Full Swap',
                rl = 'Leader',
                size = 10,
                roster = {},
                rotations = {
                    {
                        id = 'r-full',
                        name = 'Boss Full',
                        groups = {
                            { 'A1', 'A2', 'A3', 'A4', 'A5' },
                            { 'B1', 'B2', 'B3', 'B4', 'B5' },
                        },
                        bench = {},
                    },
                },
            }
            raid = {
                { name = 'A1', subgroup = 1 },
                { name = 'A2', subgroup = 1 },
                { name = 'A3', subgroup = 1 },
                { name = 'A4', subgroup = 1 },
                { name = 'B1', subgroup = 1 },
                { name = 'A5', subgroup = 2 },
                { name = 'B2', subgroup = 2 },
                { name = 'B3', subgroup = 2 },
                { name = 'B4', subgroup = 2 },
                { name = 'B5', subgroup = 2 },
            }
            moves = {}
            ok, info = s:ApplyRotationPreset(fullStatic, 1, function(r, j)
                doneReason, doneJob = r, j
            end)
            assert(ok == true and info.started == true)
            fireRosterUpdate()
            assert(doneReason == 'done', 'full swap expected done')
            assert(doneJob.movesDone == 1, 'full swap expected 1 mutual swap, got ' .. tostring(doneJob.movesDone))
            assert(moves[1] == 'swap:B1<->A5', 'expected SwapRaidSubgroup B1<->A5, got ' .. tostring(moves[1]))
            assert(raid[5].subgroup == 2 and raid[6].subgroup == 1, 'B1 in G2 and A5 in G1 after swap')

            -- 6. Already aligned check
            ok, info = s:ApplyRotationPreset(static, 1)
            assert(ok == true and info.alreadyAligned == true and info.movesDone == 0, 'alreadyAligned must be true')

            -- 7. Open-slot move (SetRaidSubgroup)
            raid[1].subgroup = 3 -- A1 moved to G3 while G1 has 4/5
            ok, info = s:ApplyRotationPreset(static, 1, function(r)
                doneReason = r
            end)
            assert(ok == true and raid[1].subgroup == 1, 'SetRaidSubgroup must move A1 back into open G1 slot')
            fireRosterUpdate()
            assert(doneReason == 'done', 'open-slot apply must finish cleanly')

            -- 8. Mid-job combat abort via PLAYER_REGEN_DISABLED
            raid[1].subgroup = 3
            raid[2].subgroup = 3
            inCombat = false
            doneReason, doneJob = nil, nil
            local function fireEvent(ev)
                for _, f in ipairs(frames) do
                    if f.events[ev] and f.scripts['OnEvent'] then
                        f.scripts['OnEvent'](f, ev)
                    end
                end
            end
            ok, info = s:ApplyRotationPreset(static, 1, function(r, j)
                doneReason, doneJob = r, j
            end)
            assert(ok == true and info.started == true and s:IsApplyingRotation() == true, 'job must remain active after first step')
            assert(doneJob == nil, 'job must not be finished yet')
            inCombat = true
            fireEvent('PLAYER_REGEN_DISABLED')
            assert(doneReason == 'combat', 'expected combat abort, got ' .. tostring(doneReason))
            assert(doneJob ~= nil and doneJob.movesDone == 1, 'expected 1 move completed before combat abort')
            assert(s:IsApplyingRotation() == false, 'apply job must be cleared after combat abort')
            local activeFrame = frames[#frames]
            assert(activeFrame.hidden == true and next(activeFrame.events) == nil, 'applyFrame must be hidden and unregistered after combat abort')

            -- 9. Event-driven C_Timer.After timeout when GROUP_ROSTER_UPDATE never arrives
            inCombat = false
            local timers = {}
            local prevCTimer = C_Timer
            C_Timer = {
                After = function(delay, fn)
                    timers[#timers + 1] = { delay = delay, fn = fn }
                end
            }
            raid[1].subgroup = 3
            doneReason, doneJob = nil, nil
            ok, info = s:ApplyRotationPreset(static, 1, function(r, j)
                doneReason, doneJob = r, j
            end)
            assert(ok == true and info.started == true and s:IsApplyingRotation() == true)
            assert(#timers == 1 and timers[1].delay == 15, 'must arm a 15s C_Timer.After timeout')
            timers[1].fn()
            assert(doneReason == 'timeout', 'expected timeout reason, got ' .. tostring(doneReason))
            assert(s:IsApplyingRotation() == false, 'apply job must be cleared on timeout')
            assert(activeFrame.hidden == true and next(activeFrame.events) == nil, 'applyFrame must be hidden and unregistered after timeout')
            C_Timer = prevCTimer

            -- 10. Bench players fill trailing raid groups from G8 downward (G8 -> G7 -> ...)
            local benchStatic = {
                id = 'st-apply-bench',
                name = 'Bench Raid',
                rl = 'Leader',
                size = 10,
                roster = {},
                rotations = {
                    {
                        id = 'r-bench',
                        name = 'Boss Bench',
                        groups = {
                            { 'A1', '', '', '', '' },
                            { 'B1', '', '', '', '' },
                        },
                        bench = { 'S1', 'S2', 'S3', 'S4', 'S5', 'S6' },
                    },
                },
            }
            raid = {
                { name = 'A1', subgroup = 1 },
                { name = 'B1', subgroup = 2 },
                { name = 'S1', subgroup = 1 },
                { name = 'S2', subgroup = 1 },
                { name = 'S3', subgroup = 2 },
                { name = 'S4', subgroup = 2 },
                { name = 'S5', subgroup = 1 },
                { name = 'S6', subgroup = 2 },
            }
            inCombat = false
            doneReason, doneJob = nil, nil
            ok, info = s:ApplyRotationPreset(benchStatic, 1, function(r, j)
                doneReason, doneJob = r, j
            end)
            assert(ok == true and info.started == true)
            for _ = 1, 15 do
                if not s:IsApplyingRotation() then break end
                fireRosterUpdate()
            end
            assert(doneReason == 'done', 'bench placement expected done, got ' .. tostring(doneReason))
            assert(raid[1].subgroup == 1 and raid[2].subgroup == 2, 'main players stay in G1/G2')
            assert(raid[3].subgroup == 8 and raid[4].subgroup == 8 and raid[5].subgroup == 8 and raid[6].subgroup == 8 and raid[7].subgroup == 8, 'first 5 bench players go to G8')
            assert(raid[8].subgroup == 7, '6th bench player overflows to G7')

            return true
        end)()
    """)
    assert res is True


def test_sync_rotation_from_raid_idempotent_and_class_fallback():
    lua = make_env(player_name='Noxter Moon')
    res = lua.eval("""
        (function()
            local s = OldKraken.GuildStatics
            local static = {
                id = 'st-sync-raid',
                name = 'Sync Raid',
                rl = 'Noxter Moon',
                size = 10,
                roster = {
                    { name = 'MainTank', classFile = 'WARRIOR', role = 'T' },
                },
                rotations = {
                    {
                        id = 'r-sync-1',
                        name = 'Boss 1',
                        groups = {
                            { 'MainTank' },
                            {},
                        },
                        bench = {},
                    },
                },
            }

            local inRaid = false
            local raid = {
                { name = 'MainTank', subgroup = 1, classFile = 'WARRIOR' },
                { name = 'PugMage', subgroup = 1, classFile = 'MAGE' },
                { name = 'PugPriest', subgroup = 1, classFile = 'PRIEST' },
                { name = 'PugRogue', subgroup = 1, classFile = 'ROGUE' },
                { name = 'PugLock', subgroup = 1, classFile = 'WARLOCK' },
                { name = 'PugOver', subgroup = 1, classFile = 'DRUID' }, -- 6th in G1 -> overflows to bench
                { name = 'SubA', subgroup = 2, classFile = 'PALADIN' },
                { name = 'SubB', subgroup = 2, classFile = 'SHAMAN' },
                { name = 'SubC', subgroup = 2, classFile = 'HUNTER' },
            }
            IsInRaid = function() return inRaid end
            GetNumGroupMembers = function() return #raid end
            GetRaidRosterInfo = function(i)
                local e = raid[i]
                if not e then return nil end
                return e.name, 0, e.subgroup, 60, e.classFile, e.classFile
            end
            UnitClass = function(unit)
                if unit == 'player' then return 'Hunter', 'HUNTER' end
            end
            GetNumGuildMembers = function() return 1 end
            GetGuildRosterInfo = function(i)
                if i == 1 then
                    return 'GuildSub', 'Member', 3, 60, 'Priest', 'Orgrimmar', '', '', true, 0, 'PRIEST'
                end
            end

            -- Gate: not in raid
            local ok, info = s:SyncRotationFromRaid(static, 1)
            assert(ok == false and info == 'not_in_raid', 'expected not_in_raid')

            -- First sync (9 in raid, MainTank already in preset -> 8 added, 1 skipped)
            inRaid = true
            ok, info = s:SyncRotationFromRaid(static, 1)
            assert(ok == true and info.added == 8 and info.skipped == 1 and info.totalRaid == 9,
                'first sync expected added=8 skipped=1, got ' .. tostring(info and info.added) .. '/' .. tostring(info and info.skipped))
            assert(#static.rotations[1].groups[1] == 5, 'G1 capped at 5')
            assert(#static.rotations[1].groups[2] == 3, 'G2 has 3')
            assert(#static.rotations[1].bench == 1 and static.rotations[1].bench[1] == 'PugOver', 'overflow goes to bench')

            -- RL manually moves SubA to G2? Let's invite 10th player and sync again -> NO duplicates!
            raid[#raid + 1] = { name = 'TenthGuy', subgroup = 2, classFile = 'WARRIOR' }
            ok, info = s:SyncRotationFromRaid(static, 1)
            assert(ok == true and info.added == 1 and info.skipped == 9 and info.totalRaid == 10,
                'second sync expected added=1 skipped=9, got ' .. tostring(info and info.added) .. '/' .. tostring(info and info.skipped))
            assert(#static.rotations[1].groups[2] == 4, 'only 10th player added to G2')

            -- Third sync with same raid -> 0 added
            ok, info = s:SyncRotationFromRaid(static, 1)
            assert(ok == true and info.added == 0 and info.skipped == 10, 'third sync must add 0')

            -- Fallback classFile lookups + pure DPS auto-role + hybrid override cycle
            local mt = s:GetRotationMemberInfo(static, 'MainTank', 1)
            assert(mt and mt.classFile == 'WARRIOR' and mt.role == 'T', 'static member retains full info')
            local pug = s:GetRotationMemberInfo(static, 'PugMage', 1)
            assert(pug and pug.classFile == 'MAGE' and pug.role == 'D' and pug.isExternal == true, 'pure DPS pug auto-gets D role')
            local me = s:GetRotationMemberInfo(static, 'Noxter Moon', 1)
            assert(me and me.classFile == 'HUNTER' and me.role == 'D' and me.isExternal == true, 'self Hunter resolves classFile + D role')
            local gSub = s:GetRotationMemberInfo(static, 'GuildSub', 1)
            assert(gSub and gSub.classFile == 'PRIEST' and gSub.role == nil and gSub.isExternal == true, 'hybrid guild sub defaults to unknown role')
            -- Priest can only cycle H -> D -> nil (no Tank)
            assert(s:CycleRotationRoleOverride(static, 1, 'PugPriest') == 'H', 'priest override 1 -> H')
            assert(s:GetRotationMemberInfo(static, 'PugPriest', 1).role == 'H', 'priest override H reflected')
            local counts = s:GetRotationRoleCounts(static, 1)
            assert(counts.H >= 1, 'role counts must include overridden H')
            assert(s:CycleRotationRoleOverride(static, 1, 'PugPriest') == 'D', 'priest override 2 -> D')
            assert(s:CycleRotationRoleOverride(static, 1, 'PugPriest') == nil, 'priest override 3 -> nil')

            -- Pure DPS Mage cannot be overridden to Tank/Healer
            assert(s:CycleRotationRoleOverride(static, 1, 'PugMage') == nil, 'mage cannot cycle role override')
            assert(s:GetRotationMemberInfo(static, 'PugMage', 1).role == 'D', 'mage remains D')
            static.rotations[1].roleOverrides = static.rotations[1].roleOverrides or {}
            static.rotations[1].roleOverrides['PugMage'] = 'T'
            assert(s:GetRotationMemberInfo(static, 'PugMage', 1).role == 'D', 'stale mage T override ignored')
            static.rotations[1].roleOverrides['PugMage'] = nil

            -- Shaman (WoW Forever) allows T -> H -> D -> nil
            assert(s:CycleRotationRoleOverride(static, 1, 'SubB') == 'T', 'shaman override 1 -> T')
            assert(s:CycleRotationRoleOverride(static, 1, 'SubB') == 'H', 'shaman override 2 -> H')
            assert(s:CycleRotationRoleOverride(static, 1, 'SubB') == 'D', 'shaman override 3 -> D')
            assert(s:CycleRotationRoleOverride(static, 1, 'SubB') == nil, 'shaman override 4 -> nil')

            -- Static roster member role override stays local to the rotation preset
            -- Warrior (base T) cycles straight to D on first click, then back to nil (T)
            local baseBefore = s:GetRotationMemberInfo(static, 'MainTank', 1)
            assert(baseBefore.role == 'T' and not baseBefore.isRoleOverridden, 'base role starts as T')
            assert(s:CycleRotationRoleOverride(static, 1, 'MainTank') == 'D', 'warrior static override 1 -> D (skips base T)')
            local overridden = s:GetRotationMemberInfo(static, 'MainTank', 1)
            assert(overridden.role == 'D' and overridden.baseRole == 'T' and overridden.isRoleOverridden == true, 'static member override D reflected')
            assert(overridden.classFile == 'WARRIOR', 'static member retains classFile when overridden')
            assert(static.roster[1].role == 'T', 'static roster itself must remain untouched')
            local copyPreset, copyIdx = s:AddRotationPreset(static, 'CopyBoss', 1)
            assert(copyPreset and copyIdx == 2, 'copy preset created')
            local copied = s:GetRotationMemberInfo(static, 'MainTank', 2)
            assert(copied.role == 'D' and copied.isRoleOverridden == true, 'copied preset preserves roleOverrides')
            assert(s:CycleRotationRoleOverride(static, 1, 'MainTank') == nil, 'warrior static override 2 -> nil')
            local restored = s:GetRotationMemberInfo(static, 'MainTank', 1)
            assert(restored.role == 'T' and not restored.isRoleOverridden, 'clearing override restores base role')
            assert(s:GetRotationMemberInfo(static, 'MainTank', 2).role == 'D', 'preset 1 clear must not affect preset 2')

            -- Direct SetRotationRoleOverride (used by right-click menu)
            assert(s:SetRotationRoleOverride(static, 1, 'MainTank', 'H') == nil, 'warrior cannot be set to H')
            assert(s:SetRotationRoleOverride(static, 1, 'MainTank', 'D') == 'D', 'warrior directly set to D')
            assert(s:GetRotationMemberInfo(static, 'MainTank', 1).isRoleOverridden == true, 'override active')
            assert(s:SetRotationRoleOverride(static, 1, 'MainTank', 'T') == 'T', 'setting back to base role clears override')
            assert(not s:GetRotationMemberInfo(static, 'MainTank', 1).isRoleOverridden, 'matching baseRole clears redundant override')
            assert(s:SetRotationRoleOverride(static, 1, 'PugMage', 'T') == nil, 'mage cannot be set to T')
            assert(s:SetRotationRoleOverride(static, 1, 'SubB', 'H') == 'H', 'shaman set directly to H')
            assert(s:GetRotationMemberInfo(static, 'SubB', 1).role == 'H', 'shaman role is H')
            assert(s:SetRotationRoleOverride(static, 1, 'SubB', nil) == nil, 'reset shaman role')

            -- 3-role hybrid with middle baseRole 'H' must visit ALL roles: H -> D -> T -> nil (H)
            static.roster[#static.roster + 1] = { name = 'HolyPal', classFile = 'PALADIN', role = 'H' }
            assert(s:CycleRotationRoleOverride(static, 1, 'HolyPal') == 'D', 'hybrid base H step 1 -> D')
            assert(s:CycleRotationRoleOverride(static, 1, 'HolyPal') == 'T', 'hybrid base H step 2 -> T')
            assert(s:CycleRotationRoleOverride(static, 1, 'HolyPal') == nil, 'hybrid base H step 3 -> nil (restores H)')
            assert(s:GetRotationMemberInfo(static, 'HolyPal', 1).role == 'H', 'hybrid base H restored')

            -- Returned allowed-role lists must be copies (mutating caller list cannot corrupt module table)
            local pRoles = s:GetAllowedRolesForClass('MAGE')
            pRoles[2] = 'T'
            local pRolesAgain = s:GetAllowedRolesForClass('MAGE')
            assert(#pRolesAgain == 1 and pRolesAgain[1] == 'D', 'GetAllowedRolesForClass must return a copy')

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
    assert '["Застосувати"] = "Apply"' in locale_src, "Locale.lua must translate 'Застосувати'"
    assert '["+ Із рейду"] = "+ From raid"' in locale_src, "Locale.lua must translate '+ Із рейду'"
    assert '["Б:%d/%d"] = "B:%d/%d"' in locale_src, "Locale.lua must translate 'Б:%d/%d'"
    assert "applyBtn:SetText(T('Застосувати'))" in ui_src, "rotation toolbar must expose Apply button"
    assert "syncRaidBtn:SetText(T('+ Із рейду'))" in ui_src, "rotation toolbar must expose + From raid button"
    assert "Statics:FormatRotationTSV(s, rotationPresetIdx, false)" in ui_src, "export popup must omit TSV header row for A6 paste"
    assert "rotationTopBtn:SetText(T('Ротація'))" in ui_src, "author top bar must expose Rotation button"
    assert "rotCardBtn:SetText(T('Ротація'))" in ui_src, "owner browse card must expose Rotation button"
    assert "function Statics:OpenRotation(" in ui_src, "OpenRotation helper must exist"
    roster_src = (ROOT / "GuildRoster.lua").read_text(encoding="utf-8")
    assert "command == 'rot' or command == 'rotation'" in roster_src, "/okr rot slash command must be wired"


def test_ensure_default_rotation_syncs_new_roster_members():
    lua = make_env(player_name='RL')
    lua.execute(
        """
            local s = OldKraken.GuildStatics
            local static = {
                id = 'st-sync-roster',
                name = 'Sync Test',
                size = 20,
                rl = 'RL',
                roster = {
                    { name = 'Tank1', classFile = 'WARRIOR', role = 'T' },
                    { name = 'Heal1', classFile = 'PRIEST', role = 'H' },
                    { name = 'Bench1', classFile = 'MAGE', role = 'D', reserve = true },
                },
            }
            local list = s:EnsureDefaultRotation(static)
            assert(#list == 1)
            assert(#list[1].groups[1] == 2)
            assert(#list[1].bench == 1 and list[1].bench[1] == 'Bench1')

            -- New member joins static after preset was already created
            static.roster[#static.roster + 1] = { name = 'Killork Stormhammer', classFile = 'MAGE', role = 'D' }
            s:EnsureDefaultRotation(static)
            assert(#list[1].groups[1] == 2, 'existing groups must not be disturbed')
            assert(#list[1].bench == 2 and list[1].bench[2] == 'Killork Stormhammer', 'new member must be appended to bench')

            -- Second EnsureDefaultRotation must be idempotent (no duplicate)
            s:EnsureDefaultRotation(static)
            assert(#list[1].bench == 2, 'must not duplicate already-present member on bench')
        """
    )


if __name__ == "__main__":
    test_rotation_crud_and_swaps()
    test_ensure_default_rotation_syncs_new_roster_members()
    test_tsv_import_roundtrip_and_compat()
    test_save_static_preserves_rotations()
    test_apply_rotation_preset_moves_swaps_and_gates()
    test_sync_rotation_from_raid_idempotent_and_class_fallback()
    test_rotation_ui_syntax_and_wiring()
    print("Statics boss rotation MVP checks passed")
