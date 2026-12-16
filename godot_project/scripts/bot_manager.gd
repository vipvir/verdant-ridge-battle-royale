extends Node3D
## Spawns and manages diverse AI Bots (Characters, Wild Animals, Aliens) across Verdant Ridge.

const BotAIScript := preload("res://scripts/bot_ai.gd")

const BOT_SPAWNS := [
	# Immediate Verdant Hollow & Starting Ridge encounters (visible shortly after drop!)
	{"kind": "specops",    "pos": Vector2(54, 244),   "radius": 42.0},
	{"kind": "cyber",      "pos": Vector2(-12, 256),  "radius": 45.0},
	{"kind": "wolf",       "pos": Vector2(82, 308),   "radius": 52.0},
	{"kind": "alien_grey", "pos": Vector2(-6, 332),   "radius": 48.0},
	# Verdant Hollow & Central Compound
	{"kind": "bunny",      "pos": Vector2(-60, 125),  "radius": 55.0},
	{"kind": "raptor",     "pos": Vector2(125, 195),  "radius": 60.0},
	# Terrace Farms & South Delta
	{"kind": "wolf",       "pos": Vector2(215, 290),  "radius": 58.0},
	{"kind": "scifi",      "pos": Vector2(360, 290),  "radius": 55.0},
	{"kind": "cyber",      "pos": Vector2(320, 355),  "radius": 55.0},
	# Timber Mill
	{"kind": "specops",    "pos": Vector2(-315, 115), "radius": 58.0},
	{"kind": "wolf",       "pos": Vector2(-265, 65),  "radius": 62.0},
	{"kind": "raptor",     "pos": Vector2(-360, 165), "radius": 65.0},
	# Hydro Dam & Gorge
	{"kind": "phobos",     "pos": Vector2(-345, -285),"radius": 50.0},
	{"kind": "alien_grey", "pos": Vector2(-395, -355),"radius": 52.0},
	{"kind": "scifi",      "pos": Vector2(-240, -250),"radius": 52.0},
	# Summit Citadel
	{"kind": "phobos",     "pos": Vector2(40, -145),  "radius": 55.0},
	{"kind": "bunny",      "pos": Vector2(-30, -100), "radius": 50.0},
	{"kind": "cyber",      "pos": Vector2(95, -105),  "radius": 50.0},
	# Skyline Airfield
	{"kind": "specops",    "pos": Vector2(395, -395), "radius": 62.0},
	{"kind": "scifi",      "pos": Vector2(465, -455), "radius": 62.0},
	{"kind": "alien_grey", "pos": Vector2(355, -460), "radius": 60.0},
	# Port Coral, Ironworks & Beacon Crag
	{"kind": "raptor",     "pos": Vector2(-535, 575), "radius": 65.0},
	{"kind": "bunny",      "pos": Vector2(-590, 620), "radius": 55.0},
	{"kind": "phobos",     "pos": Vector2(725, -535), "radius": 50.0},
	{"kind": "wolf",       "pos": Vector2(320, 45),   "radius": 60.0},
]

const ACTIVATION_RADIUS: float = 110.0
const SLEEP_RADIUS: float = 135.0

var _active_bots: Array = []
var _zone_check_timer: float = 0.0
var _player: Node3D = null


func _ready() -> void:
	TerrainData.ensure_loaded()
	_player = get_parent().get_node_or_null("Player") as Node3D
	for sp in BOT_SPAWNS:
		_spawn_bot(str(sp["kind"]), sp["pos"] as Vector2, float(sp["radius"]))
	_update_proximity_zones()


func _process(delta: float) -> void:
	_zone_check_timer -= delta
	if _zone_check_timer <= 0.0:
		_zone_check_timer = 0.55
		_update_proximity_zones()


func _update_proximity_zones() -> void:
	if not _player or not is_instance_valid(_player):
		_player = get_parent().get_node_or_null("Player") as Node3D
	if not _player:
		return
	var ppos := _player.global_position
	for b in _active_bots:
		if not is_instance_valid(b) or bool(b.get("is_dead")):
			continue
		var bn := b as Node3D
		var d := Vector2(bn.global_position.x - ppos.x, bn.global_position.z - ppos.z).length()
		var sleeping := bool(b.get("is_hibernating"))
		if sleeping and d <= ACTIVATION_RADIUS:
			b.call("set_hibernating", false)
		elif (not sleeping) and d >= SLEEP_RADIUS:
			b.call("set_hibernating", true)


func _find_dry_land(pos_xz: Vector2) -> Vector2:
	if TerrainData.get_height(pos_xz.x, pos_xz.y) >= 2.5:
		return pos_xz
	for r in [20.0, 40.0, 65.0, 95.0]:
		for i in range(12):
			var a := float(i) * TAU / 12.0
			var cand := pos_xz + Vector2(cos(a) * r, sin(a) * r)
			if TerrainData.get_height(cand.x, cand.y) >= 2.5:
				return cand
	return Vector2(34.0, 282.0)


func _spawn_bot(kind: String, pos_xz: Vector2, patrol_r: float) -> void:
	var dry_xz := _find_dry_land(pos_xz)
	var bot := BotAIScript.new()
	bot.setup(kind, dry_xz, patrol_r, Callable(self, "_on_bot_died"))
	add_child(bot)
	_active_bots.append(bot)
	if _player and is_instance_valid(_player):
		var d := Vector2(dry_xz.x - _player.global_position.x, dry_xz.y - _player.global_position.z).length()
		if d >= SLEEP_RADIUS:
			bot.call("set_hibernating", true)


func _on_bot_died(bot: Node3D) -> void:
	# Drop real 3D Battle Royale Loot Box where bot fell — NO infinite respawn!
	var drop_pos := bot.global_position
	var bname := str(bot.get("bot_name"))
	var world_map := get_parent().get_node_or_null("WorldMap")
	if world_map and is_instance_valid(world_map):
		_spawn_drop_crate(world_map, drop_pos, bname)
	var alive := get_alive_bots()
	if alive.is_empty() and _player and _player.has_method("_show_toast"):
		_player.call("_show_toast", "BOOYAH! ALL ENEMIES ELIMINATED!", 5.0)


func _spawn_drop_crate(world_map: Node, pos: Vector3, bot_name: String = "Enemy") -> void:
	var crate := Node3D.new()
	crate.add_to_group("br_loot")
	var sy := TerrainData.get_height(pos.x, pos.z)
	crate.position = Vector3(pos.x, maxf(pos.y, sy) + 0.04, pos.z)
	crate.set_meta("loot_type", "supply_box")
	crate.set_meta("loot_amount", 1)
	crate.set_meta("loot_label", "%s Loot Box" % bot_name)

	# Glowing ground ring so killed-bot loot crate is easy to spot
	var ring_mi := MeshInstance3D.new()
	var ring_m := CylinderMesh.new()
	ring_m.top_radius = 0.62
	ring_m.bottom_radius = 0.68
	ring_m.height = 0.04
	var ring_mat := StandardMaterial3D.new()
	ring_mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	ring_mat.albedo_color = Color(1.0, 0.78, 0.18, 0.62)
	ring_mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	ring_mi.mesh = ring_m
	ring_mi.material_override = ring_mat
	ring_mi.position.y = 0.02
	crate.add_child(ring_mi)

	var box_ps := load("res://assets/props/prop_lootbox.glb") as PackedScene
	if box_ps:
		var inst := box_ps.instantiate() as Node3D
		inst.scale = Vector3.ONE * 1.05
		crate.add_child(inst)
	else:
		var mi := MeshInstance3D.new()
		var bm := BoxMesh.new()
		bm.size = Vector3(0.60, 0.34, 0.42)
		var mat := StandardMaterial3D.new()
		mat.albedo_color = Color(0.55, 0.36, 0.20)
		mi.mesh = bm
		mi.material_override = mat
		mi.position.y = 0.17
		crate.add_child(mi)
	world_map.add_child(crate)


func get_active_bot_count() -> int:
	var c := 0
	for b in _active_bots:
		if is_instance_valid(b) and not bool(b.get("is_dead")) and not bool(b.get("is_hibernating")):
			c += 1
	return c


func get_alive_bots() -> Array:
	var out: Array = []
	for b in _active_bots:
		if is_instance_valid(b) and not bool(b.get("is_dead")):
			out.append(b)
	_active_bots = out
	return out
