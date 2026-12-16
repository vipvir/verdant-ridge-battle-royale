extends CharacterBody3D
## Multi-species Battle Royale AI Bot controller supporting:
##   - Human Characters: "bunny", "specops", "scifi", "cyber" (patrol, strafe, fire pistol/SMG)
##   - Wild Animals:     "wolf", "raptor" (prowl, stalk, sprint-chase, melee pounce)
##   - Aliens:           "phobos", "alien_grey" (patrol, plasma bolt / shockwave cleave)

const BOT_PROFILES := {
	"bunny": {
		"name": "Bunny Raider",
		"category": "character",
		"glb": "res://assets/free_fire_character.glb",
		"scale": 2.15,
		"y_off": 0.0,
		"yaw_off": PI,
		"idle": "pistol_idle",
		"walk": "pistol_walk",
		"run": "pistol_run",
		"attack": "pistol_idle",
		"die": "",
		"hp": 110.0,
		"walk_spd": 2.6,
		"run_spd": 5.0,
		"aggro_range": 48.0,
		"attack_range": 26.0,
		"ranged": true,
		"damage": 7.0,
		"cooldown": 1.05,
		"bolt_color": Color(1.0, 0.85, 0.30),
		"radius": 0.40,
		"height": 1.80,
		"hold_pistol": true,
	},
	"specops": {
		"name": "SpecOps Trooper",
		"category": "character",
		"glb": "res://assets/bot_specops.glb",
		"scale": 0.48,
		"y_off": 0.0,
		"yaw_off": PI,
		"idle": "SMGpose",
		"walk": "SMGwalk",
		"run": "SMGwalk",
		"attack": "SMGpose2",
		"die": "",
		"hp": 125.0,
		"walk_spd": 2.7,
		"run_spd": 5.1,
		"aggro_range": 52.0,
		"attack_range": 30.0,
		"ranged": true,
		"damage": 8.0,
		"cooldown": 0.90,
		"bolt_color": Color(1.0, 0.72, 0.22),
		"radius": 0.42,
		"height": 1.80,
		"hold_pistol": false,
	},
	"scifi": {
		"name": "Vanguard Exo",
		"category": "character",
		"glb": "res://assets/bot_scifi_male.glb",
		"scale": 1.05,
		"y_off": 0.0,
		"yaw_off": PI,
		"idle": "pistol_idle",
		"walk": "pistol_walk",
		"run": "pistol_run",
		"attack": "pistol_idle",
		"die": "",
		"hp": 120.0,
		"walk_spd": 2.7,
		"run_spd": 5.2,
		"aggro_range": 50.0,
		"attack_range": 28.0,
		"ranged": true,
		"damage": 8.0,
		"cooldown": 0.98,
		"bolt_color": Color(0.35, 0.85, 1.0),
		"radius": 0.42,
		"height": 1.82,
		"hold_pistol": true,
	},
	"cyber": {
		"name": "Cyber Striker",
		"category": "character",
		"glb": "res://assets/bot_cyber_girl.glb",
		"scale": 0.0108,
		"y_off": 0.0,
		"yaw_off": PI,
		"idle": "pistol_idle",
		"walk": "pistol_walk",
		"run": "pistol_run",
		"attack": "pistol_idle",
		"die": "",
		"hp": 105.0,
		"walk_spd": 2.8,
		"run_spd": 5.3,
		"aggro_range": 48.0,
		"attack_range": 26.0,
		"ranged": true,
		"damage": 7.5,
		"cooldown": 0.92,
		"bolt_color": Color(1.0, 0.35, 0.82),
		"radius": 0.38,
		"height": 1.74,
		"hold_pistol": true,
	},
	"wolf": {
		"name": "Alpha Wolf",
		"category": "animal",
		"glb": "res://assets/bot_wolf.glb",
		"scale": 0.92,
		"y_off": 0.62,
		"yaw_off": PI,
		"idle": "04_Idle",
		"walk": "02_walk",
		"run": "01_Run",
		"attack": "01_Run",
		"die": "05_site",
		"hp": 85.0,
		"walk_spd": 2.9,
		"run_spd": 6.0,
		"aggro_range": 38.0,
		"attack_range": 2.4,
		"ranged": false,
		"damage": 9.0,
		"cooldown": 1.05,
		"bolt_color": Color(1.0, 0.55, 0.2),
		"radius": 0.52,
		"height": 1.05,
		"hold_pistol": false,
	},
	"raptor": {
		"name": "Apex Raptor",
		"category": "animal",
		"glb": "res://assets/bot_raptor.glb",
		"scale": 1.45,
		"y_off": 0.0,
		"yaw_off": PI * 0.5,
		"idle": "Idle",
		"walk": "SlowWalk",
		"run": "FastWalk",
		"attack": "Attack",
		"die": "Die",
		"hp": 130.0,
		"walk_spd": 3.1,
		"run_spd": 6.4,
		"aggro_range": 42.0,
		"attack_range": 2.7,
		"ranged": false,
		"damage": 12.0,
		"cooldown": 1.00,
		"bolt_color": Color(1.0, 0.45, 0.15),
		"radius": 0.55,
		"height": 1.45,
		"hold_pistol": false,
	},
	"phobos": {
		"name": "Alien Phobos",
		"category": "alien",
		"glb": "res://assets/bot_alien_phobos.glb",
		"scale": 1.18,
		"y_off": 0.0,
		"yaw_off": PI,
		"idle": "zbs_phobos_qc_skeleton|zbs_idle1",
		"walk": "zbs_phobos_qc_skeleton|zbs_walk",
		"run": "zbs_phobos_qc_skeleton|zbs_run",
		"attack": "zbs_phobos_qc_skeleton|zbs_attack_justiceSwing",
		"die": "zbs_phobos_qc_skeleton|gutshot",
		"hp": 220.0,
		"walk_spd": 2.4,
		"run_spd": 5.2,
		"aggro_range": 46.0,
		"attack_range": 3.1,
		"ranged": false,
		"damage": 16.0,
		"cooldown": 1.25,
		"bolt_color": Color(0.55, 1.0, 0.25),
		"radius": 0.65,
		"height": 2.15,
		"hold_pistol": false,
	},
	"alien_grey": {
		"name": "Grey Invader",
		"category": "alien",
		"glb": "res://assets/bot_alien_grey.glb",
		"scale": 0.62,
		"y_off": 0.596,
		"yaw_off": PI,
		"idle": "pistol_idle",
		"walk": "pistol_walk",
		"run": "pistol_run",
		"attack": "pistol_idle",
		"die": "",
		"hp": 115.0,
		"walk_spd": 2.6,
		"run_spd": 5.0,
		"aggro_range": 52.0,
		"attack_range": 29.0,
		"ranged": true,
		"damage": 8.5,
		"cooldown": 1.00,
		"bolt_color": Color(0.28, 1.0, 0.45),
		"radius": 0.42,
		"height": 1.88,
		"hold_pistol": true,
	},
}

var bot_kind: String = "specops"
var bot_name: String = "SpecOps"
var category: String = "character"
var home_pos: Vector3 = Vector3.ZERO
var patrol_radius: float = 48.0

var hp: float = 100.0
var max_hp: float = 100.0
var is_dead: bool = false
var is_hibernating: bool = false

var _prof: Dictionary = {}
var _model_root: Node3D
var _anim_player: AnimationPlayer = null
var _hp_label: Label3D
var _current_anim: String = ""

var _patrol_target: Vector3 = Vector3.ZERO
var _wait_timer: float = 0.0
var _attack_timer: float = 0.0
var _attack_anim_timer: float = 0.0
var _strafe_sign: float = 1.0
var _strafe_timer: float = 2.0
var _steer_sign: float = 1.0
var _avoid_timer: float = 0.0
var _stuck_timer: float = 0.0
var _last_check_pos: Vector3 = Vector3.ZERO
var _dead_timer: float = 0.0
var _hit_flash_timer: float = 0.0
var _respawn_cb: Callable

var _rng := RandomNumberGenerator.new()


func set_hibernating(sleep: bool) -> void:
	if is_dead or is_hibernating == sleep:
		return
	is_hibernating = sleep
	visible = not sleep
	set_physics_process(not sleep)
	if _anim_player:
		_anim_player.active = not sleep
	if not sleep:
		var gy := TerrainData.get_height(global_position.x, global_position.z)
		if global_position.y < gy:
			global_position.y = gy + 0.15


func setup(kind: String, spawn_xz: Vector2, p_radius: float = 48.0, respawn_cb: Callable = Callable()) -> void:
	bot_kind = kind if BOT_PROFILES.has(kind) else "specops"
	_prof = BOT_PROFILES[bot_kind]
	bot_name = str(_prof["name"])
	category = str(_prof["category"])
	max_hp = float(_prof["hp"])
	hp = max_hp
	patrol_radius = p_radius
	_respawn_cb = respawn_cb

	var sy := TerrainData.get_height(spawn_xz.x, spawn_xz.y)
	home_pos = Vector3(spawn_xz.x, sy, spawn_xz.y)
	position = home_pos + Vector3(0.0, 0.35, 0.0)


func _ready() -> void:
	add_to_group("bots")
	_rng.randomize()
	_strafe_sign = 1.0 if _rng.randf() > 0.5 else -1.0
	_steer_sign = 1.0 if _rng.randf() > 0.5 else -1.0

	if _prof.is_empty():
		_prof = BOT_PROFILES.get(bot_kind, BOT_PROFILES["specops"])
		bot_name = str(_prof["name"])
		category = str(_prof["category"])
		max_hp = float(_prof["hp"])
		hp = max_hp

	collision_layer = 8
	collision_mask = 5
	floor_snap_length = 0.65
	floor_max_angle = 0.96

	var col := CollisionShape3D.new()
	var cap := CapsuleShape3D.new()
	cap.radius = float(_prof.get("radius", 0.42))
	cap.height = float(_prof.get("height", 1.80))
	col.shape = cap
	col.position = Vector3(0.0, cap.height * 0.5, 0.0)
	add_child(col)

	_model_root = Node3D.new()
	_model_root.name = "ModelRoot"
	add_child(_model_root)

	var glb_path := str(_prof["glb"])
	var sc := float(_prof.get("scale", 1.0))
	var y_off := float(_prof.get("y_off", 0.0))
	var yaw_off := float(_prof.get("yaw_off", PI))

	var packed := load(glb_path) as PackedScene
	if packed:
		var inst := packed.instantiate() as Node3D
		inst.scale = Vector3.ONE * sc
		inst.position = Vector3(0.0, y_off, 0.0)
		inst.rotation.y = yaw_off
		_model_root.add_child(inst)

		_anim_player = _find_anim_player(inst)
		if _anim_player:
			_configure_anim_loops(_anim_player)
			_play_anim(str(_prof.get("idle", "")), 0.1, 1.0)

		if bool(_prof.get("hold_pistol", false)):
			_attach_pistol_visual(inst)

	_hp_label = Label3D.new()
	_hp_label.billboard = BaseMaterial3D.BILLBOARD_ENABLED
	_hp_label.no_depth_test = true
	_hp_label.font_size = 28
	_hp_label.pixel_size = 0.0085
	_hp_label.outline_size = 6
	_hp_label.position = Vector3(0.0, float(_prof.get("height", 1.80)) + 0.42, 0.0)
	add_child(_hp_label)
	_refresh_label()

	_last_check_pos = global_position
	_pick_new_patrol_point()


func _find_anim_player(node: Node) -> AnimationPlayer:
	if node is AnimationPlayer:
		return node as AnimationPlayer
	for c in node.get_children():
		var r := _find_anim_player(c)
		if r:
			return r
	return null


func _find_skeleton(node: Node) -> Skeleton3D:
	if node is Skeleton3D:
		return node as Skeleton3D
	for c in node.get_children():
		var r := _find_skeleton(c)
		if r:
			return r
	return null


func _attach_pistol_visual(inst: Node3D) -> void:
	var skel := _find_skeleton(inst)
	var pistol_scene := load("res://assets/free_fire_pistol.glb") as PackedScene
	if not skel or not pistol_scene:
		return
	var hand_idx := -1
	for i in range(skel.get_bone_count()):
		var bname := skel.get_bone_name(i)
		if bname.to_lower().contains("righthand"):
			hand_idx = i
			break
	if hand_idx < 0:
		return

	var bone_att := BoneAttachment3D.new()
	bone_att.bone_name = skel.get_bone_name(hand_idx)
	skel.add_child(bone_att)

	var p_vis := pistol_scene.instantiate() as Node3D
	# Compensate cm-rigged skeletons (scale ~100 bone space under 0.01 node)
	var bname_lower := bone_att.bone_name.to_lower()
	var is_cm := (bot_kind == "bunny" or bot_kind == "cyber")
	var ps := 12.0 if is_cm else 0.12
	p_vis.scale = Vector3.ONE * ps
	p_vis.position = Vector3(0.0, 9.0, 3.0) if is_cm else Vector3(0.0, 0.09, 0.03)
	p_vis.rotation_degrees = Vector3(82.0, 0.0, -90.0)
	if bname_lower.contains("035") or bot_kind == "bunny":
		p_vis.position = Vector3(0.0, 8.5, 3.0)
	bone_att.add_child(p_vis)


func _configure_anim_loops(ap: AnimationPlayer) -> void:
	var non_loop := [
		str(_prof.get("attack", "")),
		str(_prof.get("die", "")),
	]
	for aname in ap.get_animation_list():
		var anim := ap.get_animation(aname)
		if not anim:
			continue
		if aname in non_loop and aname != str(_prof.get("idle", "")) and aname != str(_prof.get("run", "")):
			anim.loop_mode = Animation.LOOP_NONE
		else:
			anim.loop_mode = Animation.LOOP_LINEAR


func _play_anim(aname: String, blend: float = 0.16, speed: float = 1.0) -> void:
	if not _anim_player or aname == "":
		return
	if not _anim_player.has_animation(aname):
		return
	if _current_anim == aname and _anim_player.is_playing():
		_anim_player.speed_scale = speed
		return
	_current_anim = aname
	_anim_player.play(aname, blend)
	_anim_player.speed_scale = speed


func _refresh_label() -> void:
	if not _hp_label:
		return
	if is_dead:
		_hp_label.visible = false
		return
	var pct := clampf(hp / maxf(1.0, max_hp), 0.0, 1.0)
	var bars := int(round(pct * 8.0))
	var bar_str := "[%s%s]" % ["|".repeat(bars), ".".repeat(8 - bars)]
	var tag := "ALIEN" if category == "alien" else ("BEAST" if category == "animal" else "BOT")
	_hp_label.text = "%s (%s)\n%s %d" % [bot_name, tag, bar_str, int(ceil(hp))]
	if category == "alien":
		_hp_label.modulate = Color(0.45, 1.0, 0.55)
	elif category == "animal":
		_hp_label.modulate = Color(1.0, 0.72, 0.25)
	else:
		_hp_label.modulate = Color(1.0, 0.38, 0.34)


func _pick_new_patrol_point() -> void:
	for _attempt in range(10):
		var ang := _rng.randf() * TAU
		var dist := _rng.randf_range(10.0, patrol_radius)
		var px := clampf(home_pos.x + cos(ang) * dist, -940.0, 940.0)
		var pz := clampf(home_pos.z + sin(ang) * dist, -940.0, 940.0)
		var py := TerrainData.get_height(px, pz)
		if py > 2.2:
			_patrol_target = Vector3(px, py, pz)
			return
	_patrol_target = home_pos


func _find_target_actor() -> Node3D:
	var best: Node3D = null
	var best_d := float(_prof.get("aggro_range", 46.0))
	var root := get_tree().current_scene if get_tree().current_scene else get_tree().root
	var player := root.get_node_or_null("Player") as Node3D
	if player and player.get("hp") != null and float(player.get("hp")) > 0.0:
		var is_fly := bool(player.get("is_flying"))
		if not is_fly:
			var d := global_position.distance_to(player.global_position)
			if d < best_d:
				best_d = d
				best = player
	return best


func _has_line_of_sight(target: Node3D) -> bool:
	var space := get_world_3d().direct_space_state
	var eye := global_position + Vector3(0.0, float(_prof.get("height", 1.80)) * 0.72, 0.0)
	var tgt := target.global_position + Vector3(0.0, 1.15, 0.0)
	var q := PhysicsRayQueryParameters3D.create(eye, tgt)
	q.exclude = [self]
	q.collision_mask = 1 | 2 | 4
	var hit := space.intersect_ray(q)
	if hit.is_empty():
		return true
	var col_obj = hit.get("collider")
	return col_obj == target or (target.get("active_car") != null and col_obj == target.get("active_car"))


func _fire_at_target(target: Node3D) -> void:
	_attack_anim_timer = 0.42
	var atk_clip := str(_prof.get("attack", ""))
	if atk_clip != "":
		_play_anim(atk_clip, 0.10, 1.0)
	var eye := global_position + Vector3(0.0, float(_prof.get("height", 1.80)) * 0.74, 0.0)
	var aim_pos := target.global_position + Vector3(0.0, 1.15, 0.0)
	var dir := (aim_pos - eye).normalized()
	# Realistic slight spread so bot firefights are fair and dynamic
	dir = (dir + Vector3(_rng.randf_range(-0.045, 0.045), _rng.randf_range(-0.03, 0.03), _rng.randf_range(-0.045, 0.045))).normalized()

	var space := get_world_3d().direct_space_state
	var q := PhysicsRayQueryParameters3D.create(eye, eye + dir * 48.0)
	q.exclude = [self]
	q.collision_mask = 1 | 2 | 4
	var hit := space.intersect_ray(q)
	var end_pos: Vector3 = hit["position"] if not hit.is_empty() else (eye + dir * 40.0)

	# Tracer round / Alien plasma beam
	var dist := eye.distance_to(end_pos)
	if dist > 0.3:
		var beam := MeshInstance3D.new()
		var bm := BoxMesh.new()
		var bw := 0.055 if category == "alien" else 0.032
		bm.size = Vector3(bw, bw, dist)
		var mat := StandardMaterial3D.new()
		mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
		mat.albedo_color = _prof.get("bolt_color", Color(1.0, 0.8, 0.3))
		beam.mesh = bm
		beam.material_override = mat
		var root := get_tree().current_scene if get_tree().current_scene else get_tree().root
		root.add_child(beam)
		beam.global_position = eye.lerp(end_pos, 0.5)
		beam.look_at(end_pos, Vector3.UP)
		get_tree().create_timer(0.09).timeout.connect(beam.queue_free)

	if not hit.is_empty():
		var col_obj = hit.get("collider")
		if col_obj and col_obj.has_method("take_damage"):
			col_obj.take_damage(float(_prof.get("damage", 7.0)), bot_name)
		elif col_obj and col_obj == target.get("active_car") and target.has_method("take_damage"):
			target.take_damage(float(_prof.get("damage", 7.0)) * 0.5, bot_name)


func _melee_target(target: Node3D) -> void:
	_attack_anim_timer = 0.55
	var atk_clip := str(_prof.get("attack", ""))
	if atk_clip != "":
		_play_anim(atk_clip, 0.08, 1.15)
	if global_position.distance_to(target.global_position) <= float(_prof.get("attack_range", 2.5)) + 0.8:
		if target.has_method("take_damage"):
			target.take_damage(float(_prof.get("damage", 10.0)), bot_name)


func take_damage(amount: float, attacker: Node = null) -> void:
	if is_dead:
		return
	hp = maxf(0.0, hp - amount)
	_hit_flash_timer = 0.14
	_refresh_label()
	if attacker and attacker is Node3D:
		# Face attacker when shot
		var dir := ((attacker as Node3D).global_position - global_position)
		dir.y = 0.0
		if dir.length() > 0.1:
			_model_root.rotation.y = atan2(-dir.x, -dir.z)

	if hp <= 0.0:
		is_dead = true
		_dead_timer = 5.5
		collision_layer = 0
		velocity = Vector3.ZERO
		_refresh_label()
		var die_clip := str(_prof.get("die", ""))
		if die_clip != "" and _anim_player and _anim_player.has_animation(die_clip):
			_play_anim(die_clip, 0.12, 1.0)
		else:
			_model_root.rotation.x = -1.42
			_model_root.position.y = 0.28
		if attacker and attacker.has_method("register_kill"):
			attacker.register_kill(bot_name)
		if _respawn_cb.is_valid():
			_respawn_cb.call(self)


func _steer_around_obstacles(wish_dir: Vector3) -> Vector3:
	if is_on_wall():
		_avoid_timer = 0.75
		_steer_sign = -_steer_sign if _rng.randf() < 0.25 else _steer_sign
	if _avoid_timer > 0.0:
		return wish_dir.rotated(Vector3.UP, _steer_sign * 1.15)

	var space := get_world_3d().direct_space_state
	var origin := global_position + Vector3(0.0, 0.75, 0.0)
	var q := PhysicsRayQueryParameters3D.create(origin, origin + wish_dir * 2.4)
	q.exclude = [self]
	q.collision_mask = 1 | 4
	var hit := space.intersect_ray(q)
	if not hit.is_empty():
		var left_dir := wish_dir.rotated(Vector3.UP, 0.75)
		var q_l := PhysicsRayQueryParameters3D.create(origin, origin + left_dir * 2.6)
		q_l.exclude = [self]
		q_l.collision_mask = 1 | 4
		if space.intersect_ray(q_l).is_empty():
			return left_dir
		return wish_dir.rotated(Vector3.UP, -0.75)
	return wish_dir


func _physics_process(delta: float) -> void:
	if is_dead:
		_dead_timer -= delta
		if _dead_timer <= 0.0:
			queue_free()
		return

	if _attack_timer > 0.0:
		_attack_timer = maxf(0.0, _attack_timer - delta)
	if _attack_anim_timer > 0.0:
		_attack_anim_timer = maxf(0.0, _attack_anim_timer - delta)
	if _avoid_timer > 0.0:
		_avoid_timer = maxf(0.0, _avoid_timer - delta)

	# Distance culling for label & off-screen AI simplicity
	var cam := get_viewport().get_camera_3d()
	if cam and _hp_label:
		var cam_d := global_position.distance_to(cam.global_position)
		_hp_label.visible = (cam_d < 55.0)
		if cam_d > 165.0:
			# Lightweight idle/slow-patrol when very far away
			if _anim_player and _anim_player.is_playing():
				_anim_player.speed_scale = 0.5

	if not is_on_floor():
		velocity.y -= 24.0 * delta

	var target := _find_target_actor()
	var move_dir := Vector3.ZERO
	var target_spd := 0.0
	var is_running := false

	if target:
		var to_t := target.global_position - global_position
		to_t.y = 0.0
		var dist := to_t.length()
		var face_dir := to_t.normalized() if dist > 0.05 else Vector3.FORWARD
		var ranged := bool(_prof.get("ranged", false))
		var atk_r := float(_prof.get("attack_range", 26.0))

		if ranged:
			if dist <= atk_r and _has_line_of_sight(target):
				_model_root.rotation.y = lerp_angle(_model_root.rotation.y, atan2(-face_dir.x, -face_dir.z), delta * 12.0)
				if _attack_timer <= 0.0:
					_attack_timer = float(_prof.get("cooldown", 1.0)) + _rng.randf_range(0.0, 0.25)
					_fire_at_target(target)
				if _attack_anim_timer > 0.0:
					# Brief steady aim/recoil pause while firing
					move_dir = Vector3.ZERO
					target_spd = 0.0
				else:
					_strafe_timer -= delta
					if _strafe_timer <= 0.0:
						_strafe_timer = _rng.randf_range(1.6, 3.0)
						_strafe_sign = -_strafe_sign
					var side := Vector3(-face_dir.z, 0.0, face_dir.x) * _strafe_sign
					if bot_kind == "bunny":
						move_dir = (side - face_dir * 0.35).normalized() if dist < 9.0 else side
						target_spd = float(_prof.get("walk_spd", 2.6)) * 0.62
					elif dist > atk_r * 0.72:
						move_dir = (face_dir * 0.72 + side * 0.45).normalized()
						target_spd = float(_prof.get("walk_spd", 2.6)) * 0.58
					else:
						move_dir = Vector3.ZERO
						target_spd = 0.0
			else:
				is_running = true
				target_spd = float(_prof.get("run_spd", 5.0))
				move_dir = _steer_around_obstacles(face_dir)
		else:
			if dist <= atk_r:
				_model_root.rotation.y = lerp_angle(_model_root.rotation.y, atan2(-face_dir.x, -face_dir.z), delta * 12.0)
				if _attack_timer <= 0.0:
					_attack_timer = float(_prof.get("cooldown", 1.1))
					_melee_target(target)
			else:
				is_running = true
				target_spd = float(_prof.get("run_spd", 9.0))
				move_dir = _steer_around_obstacles(face_dir)
	else:
		# Patrol around home POI
		if _wait_timer > 0.0:
			_wait_timer -= delta
		else:
			var to_p := _patrol_target - global_position
			to_p.y = 0.0
			if to_p.length() < 2.2:
				_wait_timer = _rng.randf_range(1.2, 3.0)
				_pick_new_patrol_point()
			else:
				var wish := to_p.normalized()
				# Avoid walking into deep ocean/river
				var ahead := global_position + wish * 3.0
				if TerrainData.get_height(ahead.x, ahead.z) < 1.2:
					_pick_new_patrol_point()
				else:
					move_dir = _steer_around_obstacles(wish)
					target_spd = float(_prof.get("walk_spd", 4.0))

	if move_dir.length() > 0.05:
		velocity.x = lerpf(velocity.x, move_dir.x * target_spd, delta * 9.0)
		velocity.z = lerpf(velocity.z, move_dir.z * target_spd, delta * 9.0)
		if not target or (not bool(_prof.get("ranged", false))):
			_model_root.rotation.y = lerp_angle(_model_root.rotation.y, atan2(-move_dir.x, -move_dir.z), delta * 10.0)
		# Hop over low ledges if stuck against wall
		_stuck_timer += delta
		if _stuck_timer > 1.2:
			if global_position.distance_to(_last_check_pos) < 0.35 and is_on_floor():
				velocity.y = 6.8
				_steer_sign = -_steer_sign
				_avoid_timer = 0.9
			_last_check_pos = global_position
			_stuck_timer = 0.0
	else:
		velocity.x = lerpf(velocity.x, 0.0, delta * 10.0)
		velocity.z = lerpf(velocity.z, 0.0, delta * 10.0)

	move_and_slide()

	var fh := TerrainData.get_height(global_position.x, global_position.z)
	if global_position.y < fh - 0.08:
		global_position.y = fh
		if velocity.y < 0.0:
			velocity.y = 0.0

	# Update AnimationPlayer state matched to real ground speed
	if _attack_anim_timer <= 0.0:
		var horiz := Vector2(velocity.x, velocity.z).length()
		var base_walk := float(_prof.get("walk_spd", 2.6))
		if horiz > base_walk * 1.28:
			_play_anim(str(_prof.get("run", "")), 0.14, 1.0)
		elif horiz > 0.35:
			if bot_kind == "bunny" and _anim_player and target:
				var f_fwd := -_model_root.global_transform.basis.z
				var f_right := _model_root.global_transform.basis.x
				var v_dir := Vector3(velocity.x, 0.0, velocity.z).normalized()
				if absf(v_dir.dot(f_right)) > absf(v_dir.dot(f_fwd)) * 1.1:
					_play_anim("pistol_strafe_right" if v_dir.dot(f_right) >= 0.0 else "pistol_strafe_left", 0.14, 0.90)
				elif v_dir.dot(f_fwd) < -0.35:
					_play_anim("pistol_walk_backward", 0.14, 0.90)
				else:
					_play_anim(str(_prof.get("walk", "")), 0.16, clampf(horiz / maxf(base_walk, 0.1), 0.75, 1.08))
			else:
				_play_anim(str(_prof.get("walk", "")), 0.16, clampf(horiz / maxf(base_walk, 0.1), 0.75, 1.08))
		else:
			_play_anim(str(_prof.get("idle", "")), 0.18, 1.0)
