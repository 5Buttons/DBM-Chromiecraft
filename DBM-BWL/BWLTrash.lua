local mod   = DBM:NewMod("BWLTrash", "DBM-BWL", 1)
local L     = mod:GetLocalizedStrings()

mod:SetRevision("20261226024505")
mod.noStatistics = true
mod.isTrashMod = true

mod:RegisterEvents(
	"SPELL_CAST_SUCCESS 22275 19717",
	"SPELL_AURA_APPLIED 22277 22278 22279 22280 22281 22291 22428 19717 22275",
	"SPELL_AURA_REMOVED 22291",
	"PLAYER_TARGET_CHANGED",
	"UNIT_DIED"
)

local warnVuln				= mod:NewAnnounce("WarnVulnerable", 1, nil, false)
local warnEnrage			= mod:NewTargetNoFilterAnnounce(22428, 2, nil, "Tank|RemoveEnrage|Healer")
local warnFlamestrike		= mod:NewSpellAnnounce(22275, 2)
local warnRainofFire		= mod:NewSpellAnnounce(19717, 2)
local warnBroodBronze		= mod:NewTargetNoFilterAnnounce(22291, 2, nil, "Melee")

local specWarnGTFO			= mod:NewSpecialWarningGTFO(19717, nil, nil, nil, 1, 8)

local timerFlameStrikeCD	= mod:NewCDNPTimer(6.5, 22275, nil, false, nil, 2)--AC: 6.5-10.5. Off by default, since our core shows nameplate timers as bars
local timerBroodBronze		= mod:NewTargetTimer(5, 22291, nil, "Melee", nil, 3)

local lastAnnounce = {
	-- [guid] = spellId
}

local vulnMobs = {
	[12460] = true,--"Death Talon Wyrmguard"
	[12461] = true,--"Death Talon Overseer"
}

local vulnSpells = { -- {school, spell for the icon}
	[22277] = {"Fire", 11366},-- Pyroblast
	[22280] = {"Nature", 5176},-- Wrath
	[22278] = {"Frost", 116},-- Frostbolt
	[22279] = {"Shadow", 686},-- Shadow Bolt
	[22281] = {"Arcane", 5143},-- Arcane Missiles
}

local function announceVuln(guid, spellId)
	local info = vulnSpells[spellId]
	if not info or lastAnnounce[guid] == spellId then return end
	lastAnnounce[guid] = spellId
	warnVuln.icon = select(3, GetSpellInfo(info[2]))
	warnVuln:Show(L[info[1]])
end

function mod:PLAYER_TARGET_CHANGED()
	local target = UnitGUID("target")
	if not target or not vulnMobs[self:GetCIDFromGUID(target)] then return end
	announceVuln(target, select(11, DBM:UnitBuff("target", 22277, 22278, 22279, 22280)) or select(11, DBM:UnitBuff("target", 22281)))
end

-- AC: the shield is cast 4 sec into combat, when the mob is usually targeted already
function mod:SPELL_AURA_APPLIED(args)
	local spellId = args.spellId
	if vulnSpells[spellId] then
		if args.destGUID == UnitGUID("target") and vulnMobs[args:GetDestCreatureID()] then
			announceVuln(args.destGUID, spellId)
		end
	elseif spellId == 22428 then
		warnEnrage:Show(args.destName)
	elseif spellId == 22291 then
		warnBroodBronze:CombinedShow(0.75, args.destName)
		timerBroodBronze:Start(args.destName)
	elseif (spellId == 19717 or spellId == 22275) and args:IsPlayer() and self:AntiSpam(3, 1) then
		specWarnGTFO:Show(args.spellName)
		specWarnGTFO:Play("watchfeet")
	end
end

function mod:SPELL_AURA_REMOVED(args)
	if args.spellId == 22291 then
		timerBroodBronze:Stop(args.destName)
	end
end

function mod:SPELL_CAST_SUCCESS(args)
	if args.spellId == 22275 and args:GetSrcCreatureID() == 12468 then--Death Talon Hatcher
		warnFlamestrike:Show()
		timerFlameStrikeCD:Start(nil, args.sourceGUID)
	elseif args.spellId == 19717 then
		warnRainofFire:Show()
	end
end

function mod:UNIT_DIED(args)
	local cid = self:GetCIDFromGUID(args.destGUID)
	if vulnMobs[cid] then
		table.wipe(lastAnnounce)
	elseif cid == 12468 then
		timerFlameStrikeCD:Stop(args.destGUID)
	end
end
