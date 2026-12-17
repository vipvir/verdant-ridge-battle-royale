extends Node
## Global Dhaka Last Survivor Loadout, Master Rig Characters, 43 Free Fire Armory Weapons & Skins,
## Dual-Socket Poses, Audio Keys, Emotes, Vehicles & Lobby Economy State.

signal loadout_changed

const SAVE_PATH := "user://dhaka_loadout.cfg"

var player_name: String = "VIRK_GAMER"
var player_level: int = 72
var gold_coins: int = 208724
var diamonds: int = 24580
var lobby_mode: String = "BR-RANKED"
var lobby_map: String = "VERDANT RIDGE"
var lobby_team: String = "SQUAD"

var selected_character: String = "hero"
var equipped_top: String = "original"
var equipped_pants: String = "original"
var equipped_shoes: String = "original"
var equipped_head: String = "none"
var equipped_back: String = "none"
var equipped_jacket_3d: String = "none"
var equipped_gun: String = "akm"
var equipped_gun_skin: String = "classic"
var equipped_vehicle: String = "skyline_gtr"
var equipped_vehicle_skin: String = "cyber_cyan"
var equipped_pet: String = "cyber_wolf"

const CHARACTERS := {
	"hero": {"name": "Zelina", "tag": "HD PBR BASE CHARACTER", "glb": "res://assets/characters/hero_naked.glb", "gender": "F"},
}

const FASHION_STYLES := [
	{
		"id": "original", "name": "Original Look", "rarity": "CLASSIC",
		"rarity_col": Color(0.55, 0.72, 0.90), "card_img": "res://assets/ui/fashion_card_0.png",
		"dark": Color(0.10, 0.12, 0.16), "accent": Color(0.20, 0.70, 1.0), "bright": Color(0.92, 0.96, 1.0),
		"glow": Color(0.20, 0.70, 1.0), "glow_str": 0.0, "vfx": "none",
	},
	{
		"id": "dragon_flame", "name": "Dragon Flame", "rarity": "MYTHIC",
		"rarity_col": Color(1.0, 0.38, 0.14), "card_img": "res://assets/ui/fashion_card_4.png",
		"dark": Color(0.14, 0.05, 0.04), "accent": Color(1.0, 0.34, 0.08), "bright": Color(1.0, 0.78, 0.32),
		"glow": Color(1.0, 0.42, 0.10), "glow_str": 1.35, "vfx": "flame",
	},
	{
		"id": "cyber_volt", "name": "Cyber Volt", "rarity": "GOLD",
		"rarity_col": Color(0.18, 0.85, 1.0), "card_img": "res://assets/ui/fashion_card_2.png",
		"dark": Color(0.06, 0.12, 0.22), "accent": Color(0.10, 0.82, 1.0), "bright": Color(0.85, 0.97, 1.0),
		"glow": Color(0.15, 0.88, 1.0), "glow_str": 1.30, "vfx": "lightning",
	},
	{
		"id": "royal_emperor", "name": "Pharaoh Gold", "rarity": "MYTHIC",
		"rarity_col": Color(0.98, 0.80, 0.22), "card_img": "res://assets/ui/fashion_card_3.png",
		"dark": Color(0.12, 0.10, 0.07), "accent": Color(0.98, 0.78, 0.18), "bright": Color(1.0, 0.94, 0.65),
		"glow": Color(1.0, 0.82, 0.22), "glow_str": 1.25, "vfx": "gold",
	},
	{
		"id": "shadow_rebel", "name": "Shadow Rebel", "rarity": "GOLD",
		"rarity_col": Color(0.96, 0.72, 0.14), "card_img": "res://assets/ui/fashion_card_0.png",
		"dark": Color(0.08, 0.09, 0.12), "accent": Color(0.94, 0.12, 0.18), "bright": Color(0.94, 0.95, 0.97),
		"glow": Color(1.0, 0.15, 0.20), "glow_str": 1.10, "vfx": "flame",
	},
	{
		"id": "neon_violet", "name": "Neon Phantom", "rarity": "MYTHIC",
		"rarity_col": Color(0.82, 0.32, 1.0), "card_img": "res://assets/ui/fashion_card_8.png",
		"dark": Color(0.10, 0.06, 0.16), "accent": Color(0.78, 0.28, 1.0), "bright": Color(0.95, 0.82, 1.0),
		"glow": Color(0.85, 0.35, 1.0), "glow_str": 1.25, "vfx": "lightning",
	},
]

const WEAPON_LIST := [
	# AR (10)
	"akm", "an94", "aug", "famas", "g36", "groza", "m4a1", "scar", "xm8", "honey_badger",
	# SMG (7)
	"mp40", "mp5", "p90", "thompson", "ump", "vector", "vss",
	# Shotguns (8)
	"m1014", "m1887", "mag7", "spas12", "charge_buster", "trogon", "remington", "origin12",
	# Marksman & Sniper (7)
	"sks", "svd", "woodpecker", "awm", "kar98k", "m24_sniper", "m82b",
	# LMG & Sidearms (6)
	"m249", "m60", "kord", "deagle", "m500", "mini_uzi",
	# Launchers & Melee (5)
	"crossbow", "m79", "fgl24", "katana", "pan",
]

const WEAPONS := {
	# AR (10)
	"akm":          {"name": "AKM",           "cat": "AR",       "anim": "rifle",  "pose": "rifle_cradle",      "sfx": "fire_ar",       "slot": "m4",     "glb": "res://assets/props/akm.glb",           "dmg": 36.0, "rate": 0.11,  "mag": 30, "range": 180.0},
	"an94":         {"name": "AN94",          "cat": "AR",       "anim": "rifle",  "pose": "rifle_cradle",      "sfx": "fire_ar",       "slot": "m4",     "glb": "res://assets/props/an94.glb",          "dmg": 34.0, "rate": 0.10,  "mag": 30, "range": 185.0},
	"aug":          {"name": "AUG",           "cat": "AR",       "anim": "rifle",  "pose": "vertical_foregrip", "sfx": "fire_ar",       "slot": "m4",     "glb": "res://assets/props/aug.glb",           "dmg": 31.0, "rate": 0.095, "mag": 35, "range": 190.0},
	"famas":        {"name": "FAMAS",         "cat": "AR",       "anim": "rifle",  "pose": "rifle_cradle",      "sfx": "fire_ar",       "slot": "m4",     "glb": "res://assets/props/famas.glb",         "dmg": 30.0, "rate": 0.085, "mag": 30, "range": 175.0},
	"g36":          {"name": "G36",           "cat": "AR",       "anim": "rifle",  "pose": "rifle_cradle",      "sfx": "fire_ar",       "slot": "m4",     "glb": "res://assets/props/g36.glb",           "dmg": 32.0, "rate": 0.10,  "mag": 30, "range": 185.0},
	"groza":        {"name": "Groza",         "cat": "AR",       "anim": "rifle",  "pose": "vertical_foregrip", "sfx": "fire_ar",       "slot": "m4",     "glb": "res://assets/props/groza.glb",         "dmg": 38.0, "rate": 0.10,  "mag": 30, "range": 195.0},
	"m4a1":         {"name": "M4A1",          "cat": "AR",       "anim": "rifle",  "pose": "rifle_cradle",      "sfx": "fire_ar",       "slot": "m4",     "glb": "res://assets/props/m4a1.glb",          "dmg": 29.0, "rate": 0.095, "mag": 30, "range": 190.0},
	"scar":         {"name": "SCAR",          "cat": "AR",       "anim": "rifle",  "pose": "rifle_cradle",      "sfx": "fire_ar",       "slot": "m4",     "glb": "res://assets/props/scar.glb",          "dmg": 33.0, "rate": 0.105, "mag": 30, "range": 185.0},
	"xm8":          {"name": "XM8",           "cat": "AR",       "anim": "rifle",  "pose": "rifle_cradle",      "sfx": "fire_ar",       "slot": "m4",     "glb": "res://assets/props/xm8.glb",           "dmg": 33.0, "rate": 0.098, "mag": 30, "range": 190.0},
	"honey_badger": {"name": "Honey Badger",  "cat": "AR",       "anim": "rifle",  "pose": "rifle_cradle",      "sfx": "fire_smg",      "slot": "m4",     "glb": "res://assets/props/honey_badger.glb",  "dmg": 30.0, "rate": 0.088, "mag": 30, "range": 165.0},

	# SMG (7)
	"mp40":         {"name": "MP40",          "cat": "SMG",      "anim": "rifle",  "pose": "rifle_cradle",      "sfx": "fire_smg",      "slot": "m4",     "glb": "res://assets/props/mp40.glb",          "dmg": 23.0, "rate": 0.068, "mag": 24, "range": 115.0},
	"mp5":          {"name": "MP5",           "cat": "SMG",      "anim": "rifle",  "pose": "vertical_foregrip", "sfx": "fire_smg",      "slot": "m4",     "glb": "res://assets/props/mp5.glb",           "dmg": 25.0, "rate": 0.078, "mag": 30, "range": 125.0},
	"p90":          {"name": "P90",           "cat": "SMG",      "anim": "rifle",  "pose": "vertical_foregrip", "sfx": "fire_smg",      "slot": "m4",     "glb": "res://assets/props/p90.glb",           "dmg": 24.0, "rate": 0.072, "mag": 50, "range": 125.0},
	"thompson":     {"name": "Thompson",      "cat": "SMG",      "anim": "rifle",  "pose": "vertical_foregrip", "sfx": "fire_smg",      "slot": "m4",     "glb": "res://assets/props/thompson.glb",      "dmg": 27.0, "rate": 0.082, "mag": 42, "range": 130.0},
	"ump":          {"name": "UMP",           "cat": "SMG",      "anim": "rifle",  "pose": "rifle_cradle",      "sfx": "fire_smg",      "slot": "m4",     "glb": "res://assets/props/ump.glb",           "dmg": 28.0, "rate": 0.086, "mag": 30, "range": 140.0},
	"vector":       {"name": "Vector",        "cat": "SMG",      "anim": "rifle",  "pose": "vertical_foregrip", "sfx": "fire_smg",      "slot": "m4",     "glb": "res://assets/props/vector.glb",        "dmg": 22.0, "rate": 0.062, "mag": 25, "range": 110.0},
	"vss":          {"name": "VSS",           "cat": "SMG",      "anim": "rifle",  "pose": "rifle_cradle",      "sfx": "fire_smg",      "slot": "m4",     "glb": "res://assets/props/vss.glb",           "dmg": 34.0, "rate": 0.12,  "mag": 20, "range": 175.0},

	# Shotguns (8)
	"m1014":        {"name": "M1014",         "cat": "SG",       "anim": "rifle",  "pose": "shotgun_pump",      "sfx": "fire_shotgun",  "slot": "m4",     "glb": "res://assets/props/m1014.glb",         "dmg": 62.0, "rate": 0.36,  "mag": 7,  "range": 48.0},
	"m1887":        {"name": "M1887",         "cat": "SG",       "anim": "rifle",  "pose": "shotgun_pump",      "sfx": "fire_shotgun",  "slot": "m4",     "glb": "res://assets/props/m1887.glb",         "dmg": 84.0, "rate": 0.52,  "mag": 2,  "range": 52.0},
	"mag7":         {"name": "MAG-7",         "cat": "SG",       "anim": "rifle",  "pose": "shotgun_pump",      "sfx": "fire_shotgun",  "slot": "m4",     "glb": "res://assets/props/mag7.glb",          "dmg": 58.0, "rate": 0.28,  "mag": 8,  "range": 48.0},
	"spas12":       {"name": "SPAS12",        "cat": "SG",       "anim": "rifle",  "pose": "shotgun_pump",      "sfx": "fire_shotgun",  "slot": "m4",     "glb": "res://assets/props/spas12.glb",        "dmg": 72.0, "rate": 0.44,  "mag": 6,  "range": 50.0},
	"charge_buster":{"name": "Charge Buster", "cat": "SG",       "anim": "rifle",  "pose": "shotgun_pump",      "sfx": "fire_shotgun",  "slot": "m4",     "glb": "res://assets/props/charge_buster.glb", "dmg": 78.0, "rate": 0.48,  "mag": 4,  "range": 55.0},
	"trogon":       {"name": "Trogon",        "cat": "SG",       "anim": "rifle",  "pose": "shotgun_pump",      "sfx": "fire_shotgun",  "slot": "m4",     "glb": "res://assets/props/trogon.glb",        "dmg": 68.0, "rate": 0.34,  "mag": 12, "range": 55.0},
	"remington":    {"name": "Remington M870","cat": "SG",       "anim": "rifle",  "pose": "shotgun_pump",      "sfx": "fire_shotgun",  "slot": "m4",     "glb": "res://assets/props/remington.glb",     "dmg": 66.0, "rate": 0.50,  "mag": 6,  "range": 48.0},
	"origin12":     {"name": "Origin-12",     "cat": "SG",       "anim": "rifle",  "pose": "shotgun_pump",      "sfx": "fire_shotgun",  "slot": "m4",     "glb": "res://assets/props/origin12.glb",      "dmg": 54.0, "rate": 0.28,  "mag": 10, "range": 45.0},

	# Marksman & Sniper (7)
	"sks":          {"name": "SKS",           "cat": "SNIPER",   "anim": "rifle",  "pose": "rifle_cradle",      "sfx": "fire_sniper",   "slot": "m4",     "glb": "res://assets/props/sks.glb",           "dmg": 56.0, "rate": 0.28,  "mag": 10, "range": 240.0},
	"svd":          {"name": "SVD",           "cat": "SNIPER",   "anim": "rifle",  "pose": "rifle_cradle",      "sfx": "fire_sniper",   "slot": "m4",     "glb": "res://assets/props/svd.glb",           "dmg": 64.0, "rate": 0.32,  "mag": 10, "range": 250.0},
	"woodpecker":   {"name": "Woodpecker",    "cat": "SNIPER",   "anim": "rifle",  "pose": "rifle_cradle",      "sfx": "fire_sniper",   "slot": "m4",     "glb": "res://assets/props/woodpecker.glb",    "dmg": 66.0, "rate": 0.30,  "mag": 12, "range": 250.0},
	"awm":          {"name": "AWM",           "cat": "SNIPER",   "anim": "rifle",  "pose": "rifle_cradle",      "sfx": "fire_sniper",   "slot": "m4",     "glb": "res://assets/props/awm.glb",           "dmg": 96.0, "rate": 0.85,  "mag": 5,  "range": 280.0},
	"kar98k":       {"name": "Kar98K",        "cat": "SNIPER",   "anim": "rifle",  "pose": "rifle_cradle",      "sfx": "fire_sniper",   "slot": "m4",     "glb": "res://assets/props/kar98k.glb",        "dmg": 84.0, "rate": 0.72,  "mag": 5,  "range": 270.0},
	"m24_sniper":   {"name": "M24",           "cat": "SNIPER",   "anim": "rifle",  "pose": "rifle_cradle",      "sfx": "fire_sniper",   "slot": "m4",     "glb": "res://assets/props/m24_sniper.glb",    "dmg": 86.0, "rate": 0.72,  "mag": 5,  "range": 275.0},
	"m82b":         {"name": "M82B",          "cat": "SNIPER",   "anim": "rifle",  "pose": "rifle_cradle",      "sfx": "fire_sniper",   "slot": "m4",     "glb": "res://assets/props/m82b.glb",          "dmg": 98.0, "rate": 0.88,  "mag": 8,  "range": 280.0},

	# LMG & Sidearms (6)
	"m249":         {"name": "M249",          "cat": "LMG",      "anim": "rifle",  "pose": "vertical_foregrip", "sfx": "fire_ar",       "slot": "m4",     "glb": "res://assets/props/m249.glb",          "dmg": 34.0, "rate": 0.095, "mag": 100,"range": 195.0},
	"m60":          {"name": "M60",           "cat": "LMG",      "anim": "rifle",  "pose": "rifle_cradle",      "sfx": "fire_ar",       "slot": "m4",     "glb": "res://assets/props/m60.glb",           "dmg": 36.0, "rate": 0.105, "mag": 60, "range": 190.0},
	"kord":         {"name": "KORD",          "cat": "LMG",      "anim": "rifle",  "pose": "rifle_cradle",      "sfx": "fire_ar",       "slot": "m4",     "glb": "res://assets/props/kord.glb",          "dmg": 37.0, "rate": 0.11,  "mag": 80, "range": 200.0},
	"deagle":       {"name": "Desert Eagle",  "cat": "PISTOL",   "anim": "pistol", "pose": "pistol_cup",        "sfx": "fire_pistol",   "slot": "pistol", "glb": "res://assets/props/deagle.glb",        "dmg": 46.0, "rate": 0.25,  "mag": 7,  "range": 120.0},
	"m500":         {"name": "M500",          "cat": "PISTOL",   "anim": "pistol", "pose": "pistol_cup",        "sfx": "fire_sniper",   "slot": "pistol", "glb": "res://assets/props/m500.glb",          "dmg": 52.0, "rate": 0.34,  "mag": 5,  "range": 160.0},
	"mini_uzi":     {"name": "Mini Uzi",      "cat": "PISTOL",   "anim": "pistol", "pose": "pistol_cup",        "sfx": "fire_smg",      "slot": "pistol", "glb": "res://assets/props/mini_uzi.glb",      "dmg": 22.0, "rate": 0.068, "mag": 20, "range": 95.0},

	# Launchers & Bows + Melee (5)
	"crossbow":     {"name": "Crossbow",      "cat": "LAUNCHER", "anim": "rifle",  "pose": "vertical_foregrip", "sfx": "katana_swing",  "slot": "m4",     "glb": "res://assets/props/crossbow.glb",      "dmg": 78.0, "rate": 0.65,  "mag": 1,  "range": 165.0},
	"m79":          {"name": "M79",           "cat": "LAUNCHER", "anim": "rifle",  "pose": "shotgun_pump",      "sfx": "fire_launcher", "slot": "m4",     "glb": "res://assets/props/m79.glb",           "dmg": 95.0, "rate": 0.85,  "mag": 1,  "range": 140.0},
	"fgl24":        {"name": "FGL-24",        "cat": "LAUNCHER", "anim": "rifle",  "pose": "vertical_foregrip", "sfx": "fire_launcher", "slot": "m4",     "glb": "res://assets/props/fgl24.glb",         "dmg": 90.0, "rate": 0.80,  "mag": 1,  "range": 140.0},
	"katana":       {"name": "Katana",        "cat": "MELEE",    "anim": "katana", "pose": "katana",            "sfx": "katana_swing",  "slot": "katana", "glb": "res://assets/props/katana.glb",        "dmg": 65.0, "rate": 0.45,  "mag": 0,  "range": 3.5},
	"pan":          {"name": "Pan",           "cat": "MELEE",    "anim": "pan",    "pose": "pan",               "sfx": "katana_swing",  "slot": "katana", "glb": "res://assets/props/pan.glb",           "dmg": 58.0, "rate": 0.45,  "mag": 0,  "range": 3.5},
}

const WEAPON_SKINS := {
	"classic":      {"name": "Factory Classic", "vfx": "none",      "accent": Color(0.55, 0.60, 0.68), "glow": Color(0.55, 0.60, 0.68), "str": 0.0},
	"dragon_flame": {"name": "Dragon Flame",    "vfx": "flame",     "accent": Color(1.0, 0.32, 0.08),  "glow": Color(1.0, 0.42, 0.12),  "str": 1.45},
	"cyber_volt":   {"name": "Cyber Lightning", "vfx": "lightning", "accent": Color(0.12, 0.85, 1.0),  "glow": Color(0.18, 0.92, 1.0),  "str": 1.45},
	"pharaoh_gold": {"name": "Pharaoh Gold",    "vfx": "gold",      "accent": Color(1.0, 0.80, 0.20),  "glow": Color(1.0, 0.86, 0.30),  "str": 1.35},
	"neon_violet":  {"name": "Neon Phantom",    "vfx": "lightning", "accent": Color(0.82, 0.30, 1.0),  "glow": Color(0.88, 0.38, 1.0),  "str": 1.40},
}

const HEAD_ITEMS := {
	"none":          {"name": "No Headgear",   "sub": "ORIGINAL HEAD",    "col": Color(0.65, 0.72, 0.85), "glb": ""},
}
const BACK_ITEMS := {
	"none":        {"name": "No Back Gear",  "sub": "CLEAN BACK",    "col": Color(0.65, 0.72, 0.85), "glb": ""},
}
const JACKET_ITEMS := {
	"none":          {"name": "Base Outfit",   "sub": "DEFAULT TOP",    "col": Color(0.65, 0.72, 0.85), "glb": ""},
}

const EMOTES := [
	{"id": "emote_salute",     "name": "Salute",       "sub": "MILITARY HONOR", "col": Color(0.35, 0.88, 1.0)},
	{"id": "emote_booyah",     "name": "Booyah! Fist", "sub": "VICTORY PUMP",   "col": Color(1.0, 0.82, 0.22)},
	{"id": "emote_power_flex", "name": "Power Flex",   "sub": "AURA CHARGE",    "col": Color(1.0, 0.45, 0.18)},
	{"id": "emote_groove",     "name": "Lobby Groove", "sub": "DANCE BEAT",     "col": Color(0.88, 0.45, 1.0)},
]

const VEHICLES := {
	"skyline_gtr": {"name": "Nissan Skyline GT-R", "sub": "SPORTS COUPE",  "glb": "res://assets/vehicles/skyline_gtr.glb", "speed": 42.0, "col": Color(0.25, 0.88, 1.0)},
	"supra_a80":   {"name": "Toyota Supra A80",    "sub": "DRIFT TURBO",   "glb": "res://assets/vehicles/supra_a80.glb",   "speed": 44.0, "col": Color(1.0, 0.32, 0.20)},
	"humvee_jeep": {"name": "Tactical Humvee",     "sub": "ARMORED 4X4",   "glb": "res://assets/vehicles/humvee_jeep.glb", "speed": 34.0, "col": Color(0.86, 0.74, 0.35)},
	"moto_bike":   {"name": "Harley Chopper",      "sub": "SPEED BIKE",    "glb": "res://assets/vehicles/moto_bike.glb",   "speed": 46.0, "col": Color(0.84, 0.38, 1.0)},
	"ff_pickup":   {"name": "BR Pickup Truck",     "sub": "ISLAND 4X4",    "glb": "res://assets/vehicles/ff_pickup.glb",   "speed": 36.0, "col": Color(0.35, 0.65, 1.0)},
}

const VEHICLE_SKINS := {
	"classic":       {"name": "Factory Paint", "accent": Color(0.7, 0.7, 0.7),   "glow": Color(0.3, 0.7, 1.0),   "str": 0.0},
	"cyber_cyan":    {"name": "Cyber Neon",    "accent": Color(0.12, 0.86, 1.0), "glow": Color(0.18, 0.92, 1.0), "str": 1.15},
	"crimson_flame": {"name": "Crimson Evo",   "accent": Color(1.0, 0.22, 0.14), "glow": Color(1.0, 0.36, 0.10), "str": 1.15},
	"evo_gold":      {"name": "Gold Pharaoh",  "accent": Color(1.0, 0.80, 0.22), "glow": Color(1.0, 0.85, 0.30), "str": 1.05},
	"neon_violet":   {"name": "Violet Storm",  "accent": Color(0.82, 0.28, 1.0), "glow": Color(0.85, 0.35, 1.0), "str": 1.15},
}


func _ready() -> void:
	load_loadout()


func get_style_dict(style_id: String) -> Dictionary:
	for s in FASHION_STYLES:
		if s["id"] == style_id:
			return s
	return FASHION_STYLES[0]


func apply_bundle(style_id: String) -> void:
	equipped_top = style_id
	equipped_pants = style_id
	equipped_shoes = style_id
	save_loadout()
	loadout_changed.emit()


func set_slot(slot_name: String, val: String) -> void:
	match slot_name:
		"character": selected_character = val
		"top": equipped_top = val
		"pants": equipped_pants = val
		"shoes": equipped_shoes = val
		"head": equipped_head = val
		"back": equipped_back = val
		"jacket_3d": equipped_jacket_3d = val
		"gun": equipped_gun = val
		"gun_skin": equipped_gun_skin = val
		"vehicle": equipped_vehicle = val
		"vehicle_skin": equipped_vehicle_skin = val
		"pet": equipped_pet = val
	save_loadout()
	loadout_changed.emit()


func save_loadout() -> void:
	var cfg := ConfigFile.new()
	for k in [
		["character", selected_character], ["top", equipped_top], ["pants", equipped_pants],
		["shoes", equipped_shoes], ["head", equipped_head], ["back", equipped_back],
		["jacket_3d", equipped_jacket_3d], ["gun", equipped_gun], ["gun_skin", equipped_gun_skin],
		["vehicle", equipped_vehicle], ["vehicle_skin", equipped_vehicle_skin], ["pet", equipped_pet],
		["lobby_mode", lobby_mode], ["lobby_team", lobby_team],
	]:
		cfg.set_value("loadout", k[0], k[1])
	cfg.save(SAVE_PATH)


func load_loadout() -> void:
	var cfg := ConfigFile.new()
	if cfg.load(SAVE_PATH) != OK:
		return
	selected_character = str(cfg.get_value("loadout", "character", selected_character))
	equipped_gun = str(cfg.get_value("loadout", "gun", equipped_gun))
	equipped_gun_skin = str(cfg.get_value("loadout", "gun_skin", equipped_gun_skin))
	equipped_vehicle = str(cfg.get_value("loadout", "vehicle", equipped_vehicle))
	equipped_vehicle_skin = str(cfg.get_value("loadout", "vehicle_skin", equipped_vehicle_skin))
	equipped_pet = str(cfg.get_value("loadout", "pet", equipped_pet))
	lobby_mode = str(cfg.get_value("loadout", "lobby_mode", lobby_mode))
	lobby_team = str(cfg.get_value("loadout", "lobby_team", lobby_team))
	if not (selected_character in CHARACTERS): selected_character = "hero"
	if not (equipped_gun in WEAPONS): equipped_gun = "akm"
	if not (equipped_gun_skin in WEAPON_SKINS): equipped_gun_skin = "classic"
	if not (equipped_vehicle in VEHICLES): equipped_vehicle = "skyline_gtr"
	if not (equipped_vehicle_skin in VEHICLE_SKINS): equipped_vehicle_skin = "cyber_cyan"
