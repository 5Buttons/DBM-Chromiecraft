local mod	= DBM:NewMod("Krikthir", "DBM-Party-WotLK", 2)
local L		= mod:GetLocalizedStrings()

mod:SetRevision("20261226040000")
mod:SetCreatureID(28684)
mod:SetEncounterID(216)

mod:RegisterCombat("combat")
mod.respawnTime = 20

mod:RegisterEventsInCombat(
	"SPELL_AURA_APPLIED 52592 59368",
	"SPELL_CAST_START 52592 59368"
)

local warnCurse	= mod:NewSpellAnnounce(52592, 2)

local specWarnCurse	= mod:NewSpecialWarningYou(52592, nil, nil, nil, 1, 2)

local timerCurseCD	= mod:NewVarTimer("v27-35", 52592, nil, nil, nil, 2)

function mod:SPELL_CAST_START(args)
	if args:IsSpellID(52592, 59368) then
		warnCurse:Show()
	end
end

function mod:SPELL_AURA_APPLIED(args)
	if args:IsSpellID(52592, 59368) then
		timerCurseCD:Start()
		if args:IsPlayer() then
			specWarnCurse:Show()
			specWarnCurse:Play("targetyou")
		end
	end
end
