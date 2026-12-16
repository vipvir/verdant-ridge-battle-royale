extends Node
## Global Dhaka Last Survivor Loadout, Master Rig Characters, Armory Weapons & Skins,
## Modular Fashion Gear (Masks/Wings/Jackets/Hair), Emotes, Vehicles & Economy State.

signal loadout_changed

const SAVE_PATH := "user://dhaka_loadout.cfg"

var player_name: String = "VIRK_GAMER"
var player_level: int = 72
var gold_coins: int = 842760
var diamonds: int = 24580

var selected_character: String = "bunny"      # bunny, male1, male2, fem1, fem2
var equipped_top: String = "original"
var equipped_pants: String = "original"
var equipped_shoes: String = "original"
var equipped_head: String = "none"            # none, shadow_mask, geisha_mask, oni_mask, tactical_helm, halo_helm, sunglasses, spiky_hair
var equipped_back: String = "cyber_wings"     # none, cyber_wings, backpack
var equipped_jacket_3d: String = "none"       # none, puffer_jacket, hoodie_3d
var equipped_gun: String = "akm"
var equipped_gun_skin: String = "dragon_flame" # classic, dragon_flame, cyber_volt, pharaoh_gold, neon_violet
var equipped_vehicle: String = "skyline_gtr"  # ff_pickup, skyline_gtr, supra_a80, humvee_jeep, moto_bike
var equipped_vehicle_skin: String = "cyber_cyan"
var equipped_pet: String = "cyber_wolf"

const CHARACTERS := {
	"bunny": {"name": "Bunny Bundle", "tag": "SPECIAL BUNDLE",    "glb": "res://assets/characters/bunny_bundle.glb", "gender": "M"},
	"male1": {"name": "Vanguard",     "tag": "MALE 1 - STREET",   "glb": "res://assets/characters/male1.glb",        "gender": "M"},
	"male2": {"name": "Commando",     "tag": "MALE 2 - TACTICAL", "glb": "res://assets/characters/male2.glb",        "gender": "M"},
	"fem1":  {"name": "Cyber Girl",   "tag": "FEMALE 1 - STRIKER","glb": "res://assets/characters/fem1.glb",         "gender": "F"},
	"fem2":  {"name": "Neon Nova",    "tag": "FEMALE 2 - ASSAULT","glb": "res://assets/characters/fem2.glb",         "gender": "F"},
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
	{
		"id": "arctic_frost", "name": "Arctic Frost", "rarity": "GOLD",
		"rarity_col": Color(0.96, 0.72, 0.14), "card_img": "res://assets/ui/fashion_card_1.png",
		"dark": Color(0.78, 0.84, 0.92), "accent": Color(0.20, 0.78, 1.0), "bright": Color(0.97, 0.98, 1.0),
		"glow": Color(0.45, 0.88, 1.0), "glow_str": 0.90, "vfx": "none",
	},
	{
		"id": "crimson_oni", "name": "Crimson Oni", "rarity": "MYTHIC",
		"rarity_col": Color(0.92, 0.22, 0.28), "card_img": "res://assets/ui/fashion_card_5.png",
		"dark": Color(0.72, 0.10, 0.14), "accent": Color(0.10, 0.10, 0.12), "bright": Color(0.95, 0.25, 0.25),
		"glow": Color(1.0, 0.20, 0.18), "glow_str": 1.05, "vfx": "flame",
	},
	{
		"id": "hazard_bumble", "name": "Hazard Volt", "rarity": "EPIC",
		"rarity_col": Color(0.98, 0.78, 0.12), "card_img": "res://assets/ui/fashion_card_6.png",
		"dark": Color(0.92, 0.70, 0.08), "accent": Color(0.10, 0.10, 0.12), "bright": Color(1.0, 0.88, 0.25),
		"glow": Color(1.0, 0.82, 0.14), "glow_str": 0.85, "vfx": "gold",
	},
]

const WEAPON_LIST := [
	"akm", "m4a1", "scar", "mp40", "p90", "honey_badger",
	"m24_sniper", "remington", "origin12", "deagle", "katana", "pan",
]

const WEAPONS := {
	"akm":          {"name": "AKM Classic",       "cat": "AR",      "anim": "rifle",  "slot": "m4",     "glb": "res://assets/props/akm.glb",          "dmg": 34.0, "rate": 0.11},
	"m4a1":         {"name": "M4A1 Carbine",      "cat": "AR",      "anim": "rifle",  "slot": "m4",     "glb": "res://assets/props/m4a1.glb",         "dmg": 28.0, "rate": 0.095},
	"scar":         {"name": "FN SCAR-H",         "cat": "AR",      "anim": "rifle",  "slot": "m4",     "glb": "res://assets/props/scar.glb",         "dmg": 32.0, "rate": 0.105},
	"mp40":         {"name": "MP40 Cobra SMG",    "cat": "SMG",     "anim": "rifle",  "slot": "m4",     "glb": "res://assets/props/mp40.glb",         "dmg": 22.0, "rate": 0.072},
	"p90":          {"name": "P90 Cyber",         "cat": "SMG",     "anim": "rifle",  "slot": "m4",     "glb": "res://assets/props/p90.glb",          "dmg": 24.0, "rate": 0.075},
	"honey_badger": {"name": "Honey Badger",      "cat": "AR",      "anim": "rifle",  "slot": "m4",     "glb": "res://assets/props/honey_badger.glb", "dmg": 29.0, "rate": 0.090},
	"m24_sniper":   {"name": "M24 Sniper",        "cat": "SNIPER",  "anim": "rifle",  "slot": "m4",     "glb": "res://assets/props/m24_sniper.glb",   "dmg": 78.0, "rate": 0.65},
	"remington":    {"name": "Remington M870",    "cat": "SHOTGUN", "anim": "rifle",  "slot": "m4",     "glb": "res://assets/props/remington.glb",    "dmg": 64.0, "rate": 0.55},
	"origin12":     {"name": "Origin-12 Laser",   "cat": "SHOTGUN", "anim": "rifle",  "slot": "m4",     "glb": "res://assets/props/origin12.glb",     "dmg": 52.0, "rate": 0.28},
	"deagle":       {"name": "Gold Desert Eagle", "cat": "PISTOL",  "anim": "pistol", "slot": "pistol", "glb": "res://assets/props/deagle.glb",       "dmg": 38.0, "rate": 0.26},
	"katana":       {"name": "Sci-Fi Katana",     "cat": "MELEE",   "anim": "katana", "slot": "katana", "glb": "res://assets/props/katana.glb",       "dmg": 65.0, "rate": 0.50},
	"pan":          {"name": "Cyberpunk Pan",     "cat": "MELEE",   "anim": "pan",    "slot": "katana", "glb": "res://assets/props/pan.glb",          "dmg": 58.0, "rate": 0.50},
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
	"geisha_mask":   {"name": "Geisha Mask",   "sub": "CYBER FACE MASK",  "col": Color(1.0, 0.55, 0.78),  "glb": "res://assets/gear/geisha_mask.glb"},
	"oni_mask":      {"name": "Oni Demon",     "sub": "SAMURAI JAW",      "col": Color(1.0, 0.28, 0.22),  "glb": "res://assets/gear/oni_mask.glb"},
	"tactical_helm": {"name": "Tactical Helm", "sub": "LVL-3 VISOR",      "col": Color(0.82, 0.76, 0.50), "glb": "res://assets/gear/tactical_helm.glb"},
	"sunglasses":    {"name": "Lara Shades",   "sub": "SUNGLASSES",       "col": Color(0.35, 0.85, 1.0),  "glb": "res://assets/gear/sunglasses.glb"},
	"spiky_hair":    {"name": "Spiky Hair",    "sub": "ANIME STYLE",      "col": Color(0.82, 0.40, 1.0),  "glb": "res://assets/gear/spiky_hair.glb"},
	"shadow_mask":   {"name": "Shadow Mask",   "sub": "CRIMSON FANGS",    "col": Color(0.95, 0.22, 0.28), "glb": ""},
	"halo_helm":     {"name": "Halo Helm",     "sub": "FULL CYBER VISOR", "col": Color(0.20, 0.85, 1.0),  "glb": "res://assets/props/cyber_helm.glb"},
}

const BACK_ITEMS := {
	"none":        {"name": "No Back Gear",  "sub": "CLEAN BACK",    "col": Color(0.65, 0.72, 0.85), "glb": ""},
	"cyber_wings": {"name": "Cyber Wings",   "sub": "MECH WINGS VFX","col": Color(0.25, 0.88, 1.0),  "glb": "res://assets/gear/cyber_wings.glb"},
	"backpack":    {"name": "PUBG Backpack", "sub": "LVL-3 PACK",    "col": Color(0.75, 0.68, 0.42), "glb": "res://assets/gear/backpack.glb"},
}

const JACKET_ITEMS := {
	"none":          {"name": "Base Outfit",   "sub": "DEFAULT TOP",    "col": Color(0.65, 0.72, 0.85), "glb": ""},
	"puffer_jacket": {"name": "Puffer Jacket", "sub": "3D OVERSIZED",   "col": Color(1.0, 0.55, 0.20),  "glb": "res://assets/gear/puffer_jacket.glb"},
	"hoodie_3d":     {"name": "Cyber Hoodie",  "sub": "3D TACTICAL",    "col": Color(0.95, 0.35, 0.25), "glb": "res://assets/gear/hoodie_3d.glb"},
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
	]:
		cfg.set_value("loadout", k[0], k[1])
	cfg.save(SAVE_PATH)


func load_loadout() -> void:
	var cfg := ConfigFile.new()
	if cfg.load(SAVE_PATH) != OK:
		return
	selected_character = str(cfg.get_value("loadout", "character", selected_character))
	equipped_top = str(cfg.get_value("loadout", "top", equipped_top))
	equipped_pants = str(cfg.get_value("loadout", "pants", equipped_pants))
	equipped_shoes = str(cfg.get_value("loadout", "shoes", equipped_shoes))
	equipped_head = str(cfg.get_value("loadout", "head", equipped_head))
	equipped_back = str(cfg.get_value("loadout", "back", equipped_back))
	equipped_jacket_3d = str(cfg.get_value("loadout", "jacket_3d", equipped_jacket_3d))
	equipped_gun = str(cfg.get_value("loadout", "gun", equipped_gun))
	equipped_gun_skin = str(cfg.get_value("loadout", "gun_skin", equipped_gun_skin))
	equipped_vehicle = str(cfg.get_value("loadout", "vehicle", equipped_vehicle))
	equipped_vehicle_skin = str(cfg.get_value("loadout", "vehicle_skin", equipped_vehicle_skin))
	equipped_pet = str(cfg.get_value("loadout", "pet", equipped_pet))
	if not (selected_character in CHARACTERS): selected_character = "bunny"
	if not (equipped_gun in WEAPONS): equipped_gun = "akm"
	if not (equipped_gun_skin in WEAPON_SKINS): equipped_gun_skin = "dragon_flame"
	if not (equipped_vehicle in VEHICLES): equipped_vehicle = "skyline_gtr"
	if not (equipped_vehicle_skin in VEHICLE_SKINS): equipped_vehicle_skin = "cyber_cyan"
	if not (equipped_head in HEAD_ITEMS): equipped_head = "none"
	if not (equipped_back in BACK_ITEMS): equipped_back = "none"
	if not (equipped_jacket_3d in JACKET_ITEMS): equipped_jacket_3d = "none"
