"""The shouts the wheel offers: vanilla DialogDataAssets (/Game/Character/Shouts), with a short label each.

Every path was read from the game pak (`drg inspect extract "Character/Shouts/*"`, then `drg inspect uasset` for the
subtitles, 2026-12-04). The label is ours (the wheel needs two words); the lines the dwarf says are the game's.
The game picks one of the asset's lines each time, so "FOLLOW ME" may say "This way!" or "With me!".

The first 32 catalog entries form four default pages, with the first slot at the top.
The pages contain comedy, team calls, combat and gear. Players can rebind every slot.
"""
S = "/Game/Character/Shouts/"


def _p(sub, name):
    return "%s%s%s.%s" % (S, sub + "/" if sub else "", name, name)


VICTORY = "Mission/MissionCompleteScreen/Victory"
TOOLS = "HandlingWeaponsNTools"

# (label, asset path)
CATALOG = [
    # Page 1: short gags first, the Smart Stout monologues on the last petal.
    ("MACTERA FART", _p("SpaceRig/Bar", "Shout_Beer_Mactera_Fart")),
    ("MUSHROOM!", _p("LaserPointer", "Shout_Laserpoint_Mushroom")),
    ("WE'RE RICH!", _p("LaserPointer", "Shout_Laserpoint_Bittergem")),
    ("GOO SACK", _p("NewJan2021/Implemented", "Shout_Laserpointer_GooSack")),
    ("MEGA BURP", _p("SpaceRig/Bar", "Shout_Beer_GutWrecker_Burp")),
    ("BARREL ARMOR", _p("Prophunt", "Shout_Prophunt_DrinkEffect_Beer_Prop_Barrel")),
    ("LEAF LOVER", _p("SpaceRig/Bar", "Shout_BarOrderingLeafLovers")),
    ("SMART STOUT", _p("NewMarts2020", "Shout_Bar_Beer_SmartStout")),
    # Page 2: team calls.
    ("ROCK AND STONE", _p("SpaceRig", "Shout_Saluting")),
    ("FOLLOW ME", _p("", "Shout_Follow")),
    ("OVER HERE", _p("", "Shout_Attention")),
    ("RESUPPLY", _p("Resupply", "Shout_Resupply")),
    ("SAVE ME", _p("", "Shout_RequestRevive")),
    ("THANKS", _p("", "Shout_Revived")),
    ("TO THE POD", _p("", "Shout_LetsHeadForDroppod")),
    ("CALL MOLLY", _p("", "Shout_Molly_CallFor")),
    # Page 3: combat.
    ("LOOK UP", _p("NewJan2021/Implemented", "Shout_HeightenSense")),
    ("GRENADE", _p(TOOLS, "Shout_Grenade_Warning")),
    ("RELOADING", _p("New", "Shout_ReloadingWeapon")),
    ("OUT OF AMMO", _p(TOOLS, "Shout_OutOfAmmo")),
    ("CAREFUL", _p("", "Shout_FriendlyFire")),
    ("DIE, MONSTERS", _p("", "Shout_KillCry")),
    ("DREADNOUGHT", _p("MiniBoss_GlyhidDreadnaught", "Shout_Dreadnaught_ReactionToSpawn")),
    ("NEED A HAND", _p("", "Shout_Attention_WhileCarrying")),
    # Page 4: gear.
    ("LIGHT UP", _p(TOOLS, "Shout_LightUp")),
    ("PLATFORM UP", _p(TOOLS, "Shout_PlatformUp")),
    ("ZIPLINE READY", _p(TOOLS, "Shout_Zipline_Setup")),
    ("SENTRY UP", _p(TOOLS, "Shout_Sentry_Setup")),
    ("SHIELD UP", _p("New", "Shout_PlacingShield")),
    ("GRABBING AMMO", _p(TOOLS, "Shout_GettingSupplies")),
    ("BAG FULL", _p("", "Shout_InventoryFull")),
    ("FOLLOW MOLLY", _p("", "Shout_LetsFollowMolly")),
    # Additional catalog groups.
    ("YEAH", _p(VICTORY, "Shout_VictoryPoseYeahh")),
    ("WE DID IT", _p(VICTORY, "Shout_Victory_Celebrating")),
    ("JOB DONE", _p(VICTORY, "Shout_Victory_JobDone")),
    ("WATCH THE GUNS", _p(VICTORY, "Shout_Victory_WatchTheGuns")),
    ("YOU!", _p(VICTORY, "Shout_Victory_You")),
    ("BANG", _p(VICTORY, "Shout_Victory_FingerGun")),
    ("CUTIE", _p("NewAugust2019", "Shout_Lootbug_Petting")),
    ("BURP", _p("", "Shout_StandDown")),
    ("HELLO", _p("SpaceRig", "Shout_LateJoinWelcomeToTheTeam")),
    ("LET'S GO", _p("SpaceRig", "Shout_LastInDroppod")),
    ("HURRY UP", _p("SpaceRig", "Shout_WaitingInDroppod")),
    ("RESUPPLY HERE", _p("Resupply", "Shout_SupplyPod_Ammo_Arrived")),
    ("NO GRENADES", _p(TOOLS, "Shout_OutOfGrenades")),
    ("JAMMED", _p(TOOLS, "Shout_Jamming")),
    ("OVERHEATING", _p(TOOLS, "Shout_Overheating")),
    ("OUT OF FUEL", _p(TOOLS, "Shout_OutOfDrillfuel")),
    ("EXPLOSIVES SET", _p(TOOLS, "Shout_DetpackPlaced")),
    ("BOOM", _p(TOOLS, "Shout_Grenade_Explode")),
    ("FEELING BETTER", _p("", "Shout_Healed")),
    ("DREAD DOWN", _p("MiniBoss_GlyhidDreadnaught", "Shout_Dreadnaught_Killed")),
    ("HOARDER DOWN", _p("", "Shout_KillCry_MineralHoarder")),
    ("GOLD!", _p("", "Shout_KillCry_Crassus_Detonator")),
    ("LOOTBUG DOWN", _p("NewAugust2019", "Shout_Lootbug_KillCry")),
    ("DEPOSITING", _p("", "Shout_Molly_MakingADeposit")),
    ("BOSCO, COME", _p("Bosco", "Shout_Bosco_CallFor")),
    ("BOSCO, ATTACK", _p("Bosco", "Shout_Bosco_AttackThis")),
    ("BOSCO, LIGHT", _p("Bosco", "Shout_Bosco_LightHere")),
    ("BOSCO, MINE", _p("Bosco", "Shout_Bosco_MineThis")),
    ("THANKS, BOSCO", _p("Bosco", "Shout_Bosco_ReviveThanx")),
    ("GOOD BUG", _p("NewMarts2020", "Shout_Petting_Steeve")),
    ("WOOHOO", _p("NewMay2023/Implemented", "Shout_JetBoots_Use")),
    ("FALLING", _p("New", "Shout_GenericFalling")),
    ("GAME OVER", _p("New", "Shout_MissionFail")),
    ("COUGH", _p("", "Shout_Coughing")),
    ("ARE WE BACK?", _p("Mission/MissionCompleteScreen/Defeat", "Shout_Victory_defeat_Confused")),
    ("CAVE LEECH", _p("DwarfSpeakSep2022/Implemented", "Shout_Laserpoint_Caveleech")),
    ("BULK DETONATOR", _p("LaserPointer", "Shout_Laserpointer_GlyphidBulkDetonator")),
]

PAGE_NAMES = ["PAGE %d" % (p + 1) for p in range(4)]
SLOTS = 8                                  # per page
PAGES = [[path for _, path in CATALOG[p * SLOTS:(p + 1) * SLOTS]] for p in range(len(PAGE_NAMES))]
DEFAULT_SLOTS = [path for page in PAGES for path in page]

assert len({path for _, path in CATALOG}) == len(CATALOG), "a shout twice in the catalog"
assert all(len(label) <= 15 for label, _ in CATALOG), "labels must fit the wheel"
