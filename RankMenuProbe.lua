-- Temporary diagnostic: test Blizzard Menu API's secure responder for guild rank changes.
-- Remove this file and its TOC entry after the live test.
local frame

local function report(message)
    if OldKraken and OldKraken.Print then
        OldKraken:Print("[Rank probe] " .. tostring(message))
    else
        print("|cff2ec4b6Old Kraken|r: [Rank probe] " .. tostring(message))
    end
end

local function findMember(clubId, targetName)
    local ids = C_Club.GetClubMembers(clubId, nil)
    if type(ids) ~= "table" then return nil end
    for _, memberId in ipairs(ids) do
        local info = C_Club.GetMemberInfo(clubId, memberId)
        if info and info.name == targetName then
            return info
        end
    end
end

local function openProbe(targetName)
    if InCombatLockdown and InCombatLockdown() then
        report("cannot open during combat")
        return
    end
    if not C_Club or not C_Club.GetGuildClubId or not C_Club.GetClubMembers
        or not C_Club.GetMemberInfo or not C_Club.GetMemberInfoForSelf
        or not C_GuildInfo or not C_GuildInfo.SetGuildRankOrder
        or not C_GuildInfo.IsGuildRankAssignmentAllowed then
        report("required guild/club APIs are unavailable")
        return
    end

    local clubId = C_Club.GetGuildClubId()
    if not clubId then report("guild club ID unavailable"); return end
    local member = findMember(clubId, targetName)
    if not member or not member.guid or not member.guildRankOrder then
        report("target not found or missing GUID/rank: " .. targetName)
        return
    end
    local mine = C_Club.GetMemberInfoForSelf(clubId)
    if not mine or not mine.guildRankOrder then
        report("could not read own guild rank")
        return
    end

    if not frame then
        frame = CreateFrame("Frame", "OldKrakenRankMenuProbeFrame", UIParent, "BasicFrameTemplateWithInset")
        frame:SetSize(380, 150)
        frame:SetPoint("CENTER")
        frame:SetFrameStrata("DIALOG")
        frame:SetFrameLevel(120)
        frame:EnableMouse(true)
        table.insert(UISpecialFrames, "OldKrakenRankMenuProbeFrame")
        if frame.TitleText then frame.TitleText:SetText("Old Kraken — Rank Menu Probe") end

        frame.targetText = frame:CreateFontString(nil, "OVERLAY", "GameFontHighlight")
        frame.targetText:SetPoint("TOPLEFT", 18, -38)
        frame.targetText:SetWidth(340)
        frame.targetText:SetJustifyH("LEFT")

        frame.hint = frame:CreateFontString(nil, "OVERLAY", "GameFontHighlightSmall")
        frame.hint:SetPoint("TOPLEFT", frame.targetText, "BOTTOMLEFT", 0, -8)
        frame.hint:SetWidth(340)
        frame.hint:SetJustifyH("LEFT")
        frame.hint:SetText("Selecting a rank applies it immediately. Use a test character.")

        frame.dropdown = CreateFrame("DropdownButton", nil, frame, "WowStyle1DropdownTemplate")
        frame.dropdown:SetPoint("BOTTOMLEFT", 18, 18)
        frame.dropdown:SetWidth(210)
        frame.dropdown:SetDefaultText("Choose target rank")
    end

    frame.targetText:SetText(string.format("Target: %s  |  Current rank order: %s", targetName, tostring(member.guildRankOrder)))
    frame.targetName = targetName
    frame:Show()

    frame.dropdown:SetupMenu(function(dropdown, rootDescription)
        rootDescription:SetTag("OKR_RANK_MENU_PROBE")
        local currentRank = member.guildRankOrder
        local highest = CanGuildPromote() and (mine.guildRankOrder + 1) or currentRank
        local lowest = CanGuildDemote() and GuildControlGetNumRanks() or currentRank

        for rankOrder = highest, lowest do
            local rankText = GuildControlGetRankName(rankOrder)
            local radio = rootDescription:CreateRadio(
                rankText,
                function(value) return currentRank == value end,
                function(value)
                    if currentRank == value then return end
                    if not C_GuildInfo.IsGuildRankAssignmentAllowed(member.guid, value) then
                        report("rank assignment rejected by IsGuildRankAssignmentAllowed")
                        return
                    end
                    report("Menu responder fired; calling SetGuildRankOrder for " .. targetName .. " -> " .. tostring(value))
                    C_GuildInfo.SetGuildRankOrder(member.guid, value)
                    C_Timer.After(1, function()
                        C_GuildInfo.GuildRoster()
                        C_Timer.After(1, function()
                            local refreshed = findMember(clubId, targetName)
                            if refreshed then
                                report("verification: rank order now " .. tostring(refreshed.guildRankOrder))
                            else
                                report("verification: target no longer found")
                            end
                        end)
                    end)
                end,
                rankOrder
            )
            if not C_GuildInfo.IsGuildRankAssignmentAllowed(member.guid, rankOrder) then
                radio:SetEnabled(false)
            end
        end
    end)
end

SLASH_OLDKRAKENRANKPROBE1 = "/okr-rankprobe"
SlashCmdList.OLDKRAKENRANKPROBE = function(message)
    local targetName = (message or ""):match("^%s*(.-)%s*$")
    if targetName == "" then
        report("usage: /okr-rankprobe Character Name")
        return
    end
    local ok, err = pcall(openProbe, targetName)
    if not ok then report("error: " .. tostring(err)) end
end
