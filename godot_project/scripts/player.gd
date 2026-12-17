extends CharacterBody3D
## Third-person Battle Royale player controller (Free Fire / PUBG style):
## Supports Unarmed / Pistol / Katana, Stand / Crouch / Prone stances,
## Medkit / Energy Drink consumables, Frag Grenade, Gloo Wall, Scope ADS, and Loot Pickups.

const CinematicVFX := preload("res://scripts/cinematic_vfx.gd")

@export var walk_speed: float = 4.6
@export var sprint_speed: float = 8.8
@export var crouch_speed: float = 2.7
@export var prone_speed: float = 1.7
@export var jump_velocity: float = 7.0
@export var fly_speed: float = 38.0
@export var fly_fast_speed: float = 95.0
@export var mouse_sensitivity: float = 0.0032
@export var touch_look_sensitivity: float = 0.0055

var character_glb_path := "res://assets/characters/hero_naked.glb"
var pistol_glb_path := "res://assets/free_fire_pistol.glb"

var is_driving: bool = false
var is_flying: bool = false
var is_ads: bool = false
var active_car: Node3D = null

var equipped_weapon: String = "unarmed"   # "unarmed", "pistol", "m4", "katana"
var stance: String = "stand"              # "stand", "crouch", "prone"

# Survival & Inventory
var hp: float = 85.0
var max_hp: float = 100.0
var ep: float = 20.0
var max_ep: float = 100.0
var ammo_mag: int = 12
var mag_size: int = 12
var ammo_reserve: int = 48
var m4_mag: int = 30
var m4_mag_size: int = 30
var m4_reserve: int = 90
var medkit_count: int = 2
var drink_count: int = 3
var grenade_count: int = 3
var gloo_wall_count: int = 3
var has_katana: bool = true
var has_m4: bool = true

# Action timers
var heal_action: String = ""   # "", "medkit", "drink"
var heal_timer: float = 0.0
var heal_duration: float = 0.0
var reload_timer: float = 0.0
var melee_timer: float = 0.0
var emote_timer: float = 0.0
var _active_emote: String = ""
var _emote_idx: int = 0
var _primary_gun_id: String = "akm"
var _primary_dmg: float = 28.0
var _primary_rate: float = 0.105
var _primary_range: float = 185.0
var _primary_pose: String = "rifle_cradle"
var _primary_sfx: String = "fire_ar"
var _pistol_gun_id: String = "deagle"
var _pistol_dmg: float = 36.0
var _pistol_rate: float = 0.22
var _pistol_range: float = 120.0
var _pistol_pose: String = "pistol_cup"
var _pistol_sfx: String = "fire_pistol"
var _melee_gun_id: String = "katana"
var _left_ik: Variant = null
var _footstep_timer: float = 0.0
var kills: int = 0
var hitmarker_timer: float = 0.0
var damage_flash_timer: float = 0.0
var status_toast: String = ""
var _toast_timer: float = 0.0

# Input state driven by HUD or keyboard
var touch_move_vec: Vector2 = Vector2.ZERO
var touch_sprint: bool = false
var touch_sprint_lock: bool = false
var auto_sprint: bool = false
var touch_fire_held: bool = false
var enemy_in_crosshair: bool = false
var _aim_assist_bot: Node3D = null
var _aim_assist_point: Vector3 = Vector3.ZERO

const DROP_PLANE_PATH := "res://assets/props/drop_plane.glb"
const PARACHUTE_PATH := "res://assets/props/parachute.glb"

var drop_phase: String = "plane"   # "plane", "skydive", "parachute", "landed"
var _drop_plane: Node3D = null
var _plane_props: Array[Node3D] = []
var _plane_start := Vector3(560.0, 265.0, 680.0)
var _plane_end := Vector3(-620.0, 265.0, -700.0)
var _plane_dir: Vector3 = Vector3.FORWARD
var _plane_speed: float = 54.0
var _plane_progress: float = 0.0
var _plane_total_dist: float = 1800.0
var _parachute_root: Node3D = null
var _drop_time: float = 0.0

var _yaw: float = 0.0
var _pitch: float = -0.18
var _fire_cooldown: float = 0.0
var _recoil_kick: float = 0.0
var _muzzle_timer: float = 0.0
var _aim_face_timer: float = 0.0
var _current_anim: String = ""

var _model_root: Node3D
var _char_inst: Node3D
var _anim_player: AnimationPlayer = null
var _pistol_attachment: BoneAttachment3D = null
var _weapon_socket: Node3D
var _pistol_visual: Node3D
var _m4_visual: Node3D
var _katana_visual: Node3D
var _medkit_visual: Node3D
var _drink_visual: Node3D
var _muzzle_flash: OmniLight3D
var _muzzle_mesh: MeshInstance3D
var _cam_pivot: Node3D
var _spring_arm: SpringArm3D
var _camera: Camera3D
var _col_shape: CollisionShape3D

var _skel: Skeleton3D = null
var _bone_ids := {}


func _ready() -> void:
	TerrainData.ensure_loaded()
	if has_node("/root/AudioMgr"):
		get_node("/root/AudioMgr").stop_lobby_bgm()
	floor_snap_length = 0.85
	floor_max_angle = 0.96
	_col_shape = get_node_or_null("CollisionShape3D") as CollisionShape3D
	_setup_camera()
	_setup_character_and_weapons()
	_apply_stance_collider(true)
	call_deferred("_start_plane_drop")


func _start_plane_drop() -> void:
	drop_phase = "plane"
	is_flying = false
	is_driving = false
	_plane_progress = 0.0
	var span := _plane_end - _plane_start
	_plane_total_dist = maxf(span.length(), 100.0)
	_plane_dir = span / _plane_total_dist
	global_position = _plane_start
	velocity = Vector3.ZERO
	_yaw = atan2(-_plane_dir.x, -_plane_dir.z) + 0.35
	_pitch = -0.45
	if _col_shape:
		_col_shape.disabled = true
	if is_instance_valid(_model_root):
		_model_root.visible = false
	if is_instance_valid(_spring_arm):
		_spring_arm.collision_mask = 0
		_spring_arm.spring_length = 28.0

	var packed_plane := load(DROP_PLANE_PATH) as PackedScene
	if packed_plane:
		_drop_plane = packed_plane.instantiate() as Node3D
	if not _drop_plane:
		_drop_plane = Node3D.new()
	_drop_plane.name = "DropPlaneC130"
	var world_root := get_parent() if get_parent() else get_tree().current_scene
	world_root.add_child(_drop_plane)
	_drop_plane.global_position = _plane_start
	_drop_plane.look_at(_plane_end, Vector3.UP)
	_plane_props.clear()
	_collect_plane_props(_drop_plane)
	_show_toast("In Transport Plane — Press JUMP to drop!", 3.5)


func _collect_plane_props(node: Node) -> void:
	if node is MeshInstance3D:
		var nm := node.name.to_lower()
		if nm.begins_with("prop_") and not nm.contains("roll"):
			_plane_props.append(node as Node3D)
	for ch in node.get_children():
		_collect_plane_props(ch)


func jump_from_plane() -> void:
	if drop_phase != "plane":
		return
	drop_phase = "skydive"
	_drop_time = 0.0
	if is_instance_valid(_model_root):
		_model_root.visible = true
		_model_root.rotation = Vector3(-0.78, _yaw, 0.0)
	if is_instance_valid(_weapon_socket):
		_weapon_socket.visible = false
	if _col_shape:
		_col_shape.disabled = false
	global_position += Vector3(0.0, -4.5, 0.0)
	velocity = Vector3(_plane_dir.x * 20.0, -24.0, _plane_dir.z * 20.0)
	_show_toast("Skydiving! Steer to target or OPEN PARACHUTE", 2.8)


func open_parachute() -> void:
	if drop_phase != "skydive":
		return
	drop_phase = "parachute"
	_drop_time = 0.0
	if is_instance_valid(_model_root):
		_model_root.rotation.x = 0.0
		_model_root.rotation.z = 0.0
	if not is_instance_valid(_parachute_root):
		_parachute_root = Node3D.new()
		_parachute_root.name = "ParachuteVisual"
		var packed_chute := load(PARACHUTE_PATH) as PackedScene
		if packed_chute:
			var inst := packed_chute.instantiate() as Node3D
			if inst:
				_parachute_root.add_child(inst)
		_parachute_root.position = Vector3(0.0, 1.38, 0.0)
		_model_root.add_child(_parachute_root)
	_parachute_root.visible = true
	_parachute_root.scale = Vector3(0.08, 0.08, 0.08)
	var tw := create_tween()
	tw.tween_property(_parachute_root, "scale", Vector3.ONE, 0.42).set_trans(Tween.TRANS_BACK).set_ease(Tween.EASE_OUT)
	_show_toast("Parachute Deployed! Glide to safe ground", 2.4)


func _finish_landing(silent: bool = false) -> void:
	if drop_phase == "landed":
		return
	drop_phase = "landed"
	if is_instance_valid(_parachute_root):
		_parachute_root.visible = false
	if is_instance_valid(_model_root):
		_model_root.visible = true
		_model_root.rotation.x = 0.0
		_model_root.rotation.z = 0.0
	if is_instance_valid(_weapon_socket):
		_weapon_socket.visible = true
	if _col_shape:
		_col_shape.disabled = false
	if is_instance_valid(_spring_arm):
		_spring_arm.collision_mask = 1
	velocity = Vector3.ZERO
	if not silent:
		_show_toast("Landed! Loot weapons & survive!", 2.4)


func _setup_camera() -> void:
	_cam_pivot = Node3D.new()
	_cam_pivot.name = "CameraPivot"
	_cam_pivot.position = Vector3(0.0, 1.58, 0.0)
	add_child(_cam_pivot)

	_spring_arm = SpringArm3D.new()
	_spring_arm.name = "SpringArm3D"
	_spring_arm.spring_length = 3.05
	_spring_arm.margin = 0.25
	_spring_arm.position = Vector3(0.46, 0.14, 0.0)
	_spring_arm.collision_mask = 1
	_cam_pivot.add_child(_spring_arm)

	_camera = Camera3D.new()
	_camera.name = "PlayerCamera"
	_camera.fov = 58.0
	_camera.far = 4500.0
	_camera.current = true
	_spring_arm.add_child(_camera)


func _setup_character_and_weapons() -> void:
	_model_root = Node3D.new()
	_model_root.name = "CharacterRoot"
	add_child(_model_root)

	var gs := get_node_or_null("/root/GameState")
	var chosen_glb := character_glb_path
	if gs and (gs.selected_character in gs.CHARACTERS):
		chosen_glb = gs.CHARACTERS[gs.selected_character]["glb"]

	var char_packed := load(chosen_glb) as PackedScene
	if char_packed:
		var char_pivot := Node3D.new()
		char_pivot.rotation.y = PI
		_model_root.add_child(char_pivot)
		_char_inst = char_packed.instantiate() as Node3D
		char_pivot.add_child(_char_inst)
		var target_h := 1.90 if (gs and str(gs.CHARACTERS.get(gs.selected_character, {}).get("gender", "M")) == "F") else 1.98
		CharacterAssembler.normalize_character_scale(_char_inst, target_h)
		CharacterAssembler.polish_character_skin(_char_inst)
		if gs:
			CharacterAssembler.apply_outfit_shaders(_char_inst, gs)
		_skel = _find_skeleton(_char_inst)
		if _skel:
			_cache_mixamo_bones()
			_left_ik = CharacterAssembler.setup_left_hand_ik(_skel, _bone_ids)
		if gs:
			var st_top: Dictionary = gs.get_style_dict(gs.equipped_top)
			CharacterAssembler.attach_vfx_aura(_char_inst, str(st_top.get("vfx", "none")))
		_anim_player = _find_anim_player(_char_inst)
		if _anim_player:
			_setup_animation_loops()
			_play_anim("unarmed_idle", 0.0)
	else:
		var cap := MeshInstance3D.new()
		var cm := CapsuleMesh.new()
		cm.radius = 0.38
		cm.height = 2.0
		cap.mesh = cm
		cap.position.y = 1.0
		_model_root.add_child(cap)

	_weapon_socket = Node3D.new()
	_weapon_socket.name = "WeaponSocket"

	var attached_to_bone := false
	if _char_inst and _skel and "righthand" in _bone_ids:
		var hand_bone := _skel.get_bone_name(_bone_ids["righthand"])
		_pistol_attachment = BoneAttachment3D.new()
		_pistol_attachment.bone_name = hand_bone
		_skel.add_child(_pistol_attachment)
		_pistol_attachment.add_child(_weapon_socket)
		_weapon_socket.position = Vector3.ZERO
		attached_to_bone = true
		call_deferred("_calibrate_weapon_socket")

	if not attached_to_bone:
		_model_root.add_child(_weapon_socket)
		_weapon_socket.position = Vector3(0.35, 1.42, -0.35)

	if gs:
		var eq_id: String = gs.equipped_gun
		var wspec: Dictionary = gs.WEAPONS.get(eq_id, gs.WEAPONS["akm"])
		var wslot: String = str(wspec.get("slot", "m4"))
		if wslot == "m4":
			_primary_gun_id = eq_id
		elif wslot == "pistol":
			_pistol_gun_id = eq_id
		elif wslot == "katana":
			_melee_gun_id = eq_id
		equipped_weapon = wslot

		var pspec: Dictionary = gs.WEAPONS.get(_pistol_gun_id, gs.WEAPONS["deagle"])
		_pistol_dmg = float(pspec.get("dmg", 36.0))
		_pistol_rate = float(pspec.get("rate", 0.22))
		_pistol_range = float(pspec.get("range", 120.0))
		_pistol_pose = str(pspec.get("pose", "pistol_cup"))
		_pistol_sfx = str(pspec.get("sfx", "fire_pistol"))
		mag_size = int(pspec.get("mag", 12))
		ammo_mag = mag_size

		var mspec: Dictionary = gs.WEAPONS.get(_primary_gun_id, gs.WEAPONS["akm"])
		_primary_dmg = float(mspec.get("dmg", 28.0))
		_primary_rate = float(mspec.get("rate", 0.105))
		_primary_range = float(mspec.get("range", 185.0))
		_primary_pose = str(mspec.get("pose", "rifle_cradle"))
		_primary_sfx = str(mspec.get("sfx", "fire_ar"))
		m4_mag_size = int(mspec.get("mag", 30))
		m4_mag = m4_mag_size
		m4_reserve = m4_mag_size * 3

	# 1. Canonical Sidearm (Deagle / M500 / Mini Uzi)
	_pistol_visual = _build_canonical_slot_visual(_pistol_gun_id, gs)
	_weapon_socket.add_child(_pistol_visual)

	# 2. Canonical Primary Weapon (AKM / M4A1 / SCAR / MP40 / P90 / Honey Badger / M24 / Remington / Origin-12)
	_m4_visual = _build_canonical_slot_visual(_primary_gun_id, gs)
	_weapon_socket.add_child(_m4_visual)

	# 3. Canonical Melee Weapon (Sci-Fi Katana or Cyberpunk Pan)
	_katana_visual = _build_canonical_slot_visual(_melee_gun_id, gs)
	_weapon_socket.add_child(_katana_visual)

	# 4. Calibrated Heal Props (Medkit & Energy Drink Can) in exact RightHand palm grip
	for pair in [["medkit", "res://assets/props/medkit.glb"], ["drink", "res://assets/props/drink.glb"]]:
		var ps := load(pair[1]) as PackedScene
		if ps:
			var inst := ps.instantiate() as Node3D
			inst.transform = CharacterAssembler.get_grip_transform(pair[0])
			inst.visible = false
			_weapon_socket.add_child(inst)
			if pair[0] == "medkit":
				_medkit_visual = inst
			else:
				_drink_visual = inst

	# Muzzle effects attached to weapon socket
	_muzzle_flash = OmniLight3D.new()
	_muzzle_flash.light_color = Color(1.0, 0.78, 0.32)
	_muzzle_flash.light_energy = 0.0
	_muzzle_flash.omni_range = 8.0
	_muzzle_flash.position = Vector3(0.05, 0.28, 0.025)
	_weapon_socket.add_child(_muzzle_flash)

	_muzzle_mesh = MeshInstance3D.new()
	var sm := SphereMesh.new()
	sm.radius = 0.045
	sm.height = 0.09
	var mat := StandardMaterial3D.new()
	mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	mat.albedo_color = Color(1.0, 0.85, 0.3)
	_muzzle_mesh.mesh = sm
	_muzzle_mesh.material_override = mat
	_muzzle_mesh.position = Vector3(0.05, 0.28, 0.025)
	_muzzle_mesh.visible = false
	_weapon_socket.add_child(_muzzle_mesh)

	_sync_weapon_visibility()


func _build_canonical_slot_visual(gun_id: String, gs: Node) -> Node3D:
	if gs:
		return CharacterAssembler.build_equipped_weapon_visual(gun_id, gs)
	var root := Node3D.new()
	var packed := load("res://assets/props/%s.glb" % gun_id) as PackedScene
	if packed:
		var inst := packed.instantiate() as Node3D
		inst.transform = Transform3D(Basis.IDENTITY, Vector3(0.0, 0.04, 0.0))
		root.add_child(inst)
	return root


func trigger_emote(idx: int = -1) -> void:
	if is_driving or is_flying:
		return
	var emotes := ["emote_salute", "emote_booyah", "emote_power_flex", "emote_groove"]
	var names := ["Salute", "Booyah! Fist", "Power Flex", "Lobby Groove"]
	var chosen := idx if idx >= 0 and idx < emotes.size() else (_emote_idx % emotes.size())
	_emote_idx = (chosen + 1) % emotes.size()
	_active_emote = emotes[chosen]
	emote_timer = 2.4
	_show_toast("Emote: %s" % names[chosen], 1.8)


func _build_katana_visual() -> Node3D:
	var root := Node3D.new()
	root.name = "KatanaVisual"
	# Blade extends along RightHand +Y (forward from grip), edge facing +X (up)
	var steel := StandardMaterial3D.new()
	steel.albedo_color = Color(0.84, 0.90, 0.96)
	steel.metallic = 0.88
	steel.roughness = 0.18

	var dark := StandardMaterial3D.new()
	dark.albedo_color = Color(0.12, 0.13, 0.16)
	dark.roughness = 0.65

	var gold := StandardMaterial3D.new()
	gold.albedo_color = Color(0.90, 0.72, 0.22)
	gold.metallic = 0.85
	gold.roughness = 0.25

	var handle := MeshInstance3D.new()
	var hm := BoxMesh.new()
	hm.size = Vector3(0.032, 0.24, 0.024)
	handle.mesh = hm
	handle.material_override = dark
	handle.position = Vector3(0.0, -0.05, 0.025)
	root.add_child(handle)

	var guard := MeshInstance3D.new()
	var gm := BoxMesh.new()
	gm.size = Vector3(0.08, 0.018, 0.08)
	guard.mesh = gm
	guard.material_override = gold
	guard.position = Vector3(0.0, 0.08, 0.025)
	root.add_child(guard)

	var blade := MeshInstance3D.new()
	var bm := BoxMesh.new()
	bm.size = Vector3(0.028, 0.86, 0.010)
	blade.mesh = bm
	blade.material_override = steel
	blade.position = Vector3(0.005, 0.51, 0.025)
	root.add_child(blade)
	return root


func _calibrate_weapon_socket() -> void:
	if not is_instance_valid(_pistol_attachment) or not is_instance_valid(_weapon_socket):
		return
	var w_scale := _pistol_attachment.global_transform.basis.x.length()
	if w_scale > 0.0001:
		_weapon_socket.scale = Vector3.ONE / w_scale
	_weapon_socket.position = Vector3.ZERO


func _setup_animation_loops() -> void:
	if not _anim_player:
		return
	var looping := {
		"unarmed_idle": true,
		"unarmed_walk": true,
		"unarmed_run": true,
		"pistol_idle": true,
		"pistol_walk": true,
		"pistol_walk_backward": true,
		"pistol_strafe_left": true,
		"pistol_strafe_right": true,
		"pistol_run": true,
		"pistol_run_backward": true,
		"crouch_idle": true,
		"crouch_walk": true,
		"prone_idle": true,
		"prone_crawl": true,
		"rifle_fire": true,
		"katana_ready": true,
		"lobby_rifle_ready": true,
		"rifle_aim_pro": true,
		"rifle_walk": true,
		"rifle_run_pro": true,
		"rifle_strafe_left": true,
		"rifle_strafe_right": true,
		"rifle_run_backward": true,
		"lobby_rifle_pro": true,
		"crouch_shoot": true,
		"crouch_unarmed_idle": true,
		"prone_shoot": true,
		"skydive_freefall": true,
		"parachute_hang": true,
		"katana_walk": true,
		"pistol_aim_pro": true,
		"katana_ready_pro": true,
		"pan_ready_pro": true,
		"medkit_heal": true,
		"drink_heal": true,
		"emote_salute": true,
		"emote_booyah": true,
		"emote_power_flex": true,
		"emote_groove": true,
	}
	for anim_name in _anim_player.get_animation_list():
		var anim := _anim_player.get_animation(anim_name)
		if anim:
			anim.loop_mode = Animation.LOOP_LINEAR if anim_name in looping else Animation.LOOP_NONE


func _play_anim(anim_name: String, blend: float = 0.14, speed: float = 1.0) -> void:
	if not _anim_player or not _anim_player.has_animation(anim_name):
		return
	if _current_anim != anim_name:
		_anim_player.play(anim_name, blend, speed)
		_current_anim = anim_name
	else:
		_anim_player.speed_scale = speed


func _find_anim_player(node: Node) -> AnimationPlayer:
	if node is AnimationPlayer:
		return node
	for c in node.get_children():
		var res := _find_anim_player(c)
		if res:
			return res
	return null


func _clean_bone_token(bname: String) -> String:
	var s := bname.to_lower()
	if s.begins_with("mixamorig:"):
		s = s.substr(10)
	elif s.begins_with("mixamorig_"):
		s = s.substr(10)
	return s.split("_")[0]


func _cache_mixamo_bones() -> void:
	var wanted := {"head": true, "righthand": true, "spine2": true, "rightupleg": true}
	for i in range(_skel.get_bone_count()):
		var clean := _clean_bone_token(_skel.get_bone_name(i))
		if clean in wanted and not clean in _bone_ids:
			_bone_ids[clean] = i


func _attach_tactical_accessories() -> void:
	# Disabled for pure naked character inspection (no thigh holster or vest).
	return


func _sync_weapon_visibility() -> void:
	if is_instance_valid(_pistol_visual):
		_pistol_visual.visible = (heal_action == "") and (equipped_weapon == "pistol")
	if is_instance_valid(_m4_visual):
		_m4_visual.visible = (heal_action == "") and (equipped_weapon == "m4")
	if is_instance_valid(_katana_visual):
		_katana_visual.visible = (heal_action == "") and (equipped_weapon == "katana")
	if is_instance_valid(_medkit_visual):
		_medkit_visual.visible = (heal_action == "medkit")
	if is_instance_valid(_drink_visual):
		_drink_visual.visible = (heal_action == "drink")


func _show_toast(msg: String, duration: float = 1.8) -> void:
	status_toast = msg
	_toast_timer = duration


func _apply_stance_collider(instant: bool = false) -> void:
	if not _col_shape or not (_col_shape.shape is CapsuleShape3D):
		return
	var cap := _col_shape.shape as CapsuleShape3D
	if stance == "stand":
		cap.radius = 0.36
		cap.height = 1.82
		_col_shape.position.y = 0.91
	elif stance == "crouch":
		cap.radius = 0.38
		cap.height = 1.25
		_col_shape.position.y = 0.63
	else:
		cap.radius = 0.28
		cap.height = 0.58
		_col_shape.position.y = 0.29
	if instant and _cam_pivot:
		_cam_pivot.position.y = 1.65 if stance == "stand" else (1.08 if stance == "crouch" else 0.56)


func set_stance(new_stance: String) -> void:
	if is_driving or is_flying:
		return
	stance = new_stance
	if stance != "stand":
		touch_sprint = false
		touch_sprint_lock = false
		auto_sprint = false
	_apply_stance_collider(false)


func toggle_sprint() -> void:
	if is_driving or drop_phase != "landed":
		return
	var next_on := not (auto_sprint or touch_sprint or touch_sprint_lock)
	touch_sprint = false
	touch_sprint_lock = false
	auto_sprint = next_on
	if next_on:
		if stance != "stand":
			set_stance("stand")
		is_ads = false
		_cancel_heal()
		_show_toast("Sprint ON", 0.8)
	else:
		_show_toast("Sprint OFF", 0.8)


func toggle_crouch() -> void:
	set_stance("stand" if stance == "crouch" else "crouch")


func toggle_prone() -> void:
	set_stance("stand" if stance == "prone" else "prone")


func toggle_ads() -> void:
	if is_driving:
		return
	is_ads = not is_ads
	if is_ads:
		auto_sprint = false
		touch_sprint_lock = false
		if equipped_weapon == "unarmed":
			equip_weapon("pistol")


func equip_weapon(slot: String) -> void:
	if slot == "katana" and not has_katana:
		_show_toast("Katana not found")
		return
	if slot == "m4" and not has_m4:
		_show_toast("M4A1 Rifle not found")
		return
	equipped_weapon = slot
	_sync_weapon_visibility()
	if equipped_weapon != "pistol" and equipped_weapon != "m4":
		is_ads = false
		_aim_face_timer = 0.0
		_recoil_kick = 0.0
	if heal_action != "":
		_cancel_heal("Healing canceled")


func toggle_pistol() -> void:
	equip_weapon("unarmed" if equipped_weapon == "pistol" else "pistol")


func _cancel_heal(reason: String = "") -> void:
	if heal_action != "":
		heal_action = ""
		heal_timer = 0.0
		heal_duration = 0.0
		if reason != "":
			_show_toast(reason, 1.2)


func use_medkit() -> void:
	if is_driving or heal_action != "":
		return
	if medkit_count <= 0:
		_show_toast("No Medkits left")
		return
	if hp >= max_hp:
		_show_toast("HP is already full")
		return
	auto_sprint = false
	touch_sprint = false
	touch_sprint_lock = false
	heal_action = "medkit"
	heal_duration = 2.0
	heal_timer = 2.0
	if has_node("/root/AudioMgr"):
		get_node("/root/AudioMgr").play_sfx("heal", -2.0)
	CinematicVFX.spawn_heal_aura_vfx(self, false)


func use_drink() -> void:
	if is_driving or heal_action != "":
		return
	if drink_count <= 0:
		_show_toast("No Energy Drinks left")
		return
	if ep >= max_ep and hp >= max_hp:
		_show_toast("Energy & HP full")
		return
	auto_sprint = false
	touch_sprint = false
	touch_sprint_lock = false
	heal_action = "drink"
	heal_duration = 2.0
	heal_timer = 2.0
	if has_node("/root/AudioMgr"):
		get_node("/root/AudioMgr").play_sfx("heal", -3.0, 0.06)
	CinematicVFX.spawn_heal_aura_vfx(self, true)


func reload_pistol() -> void:
	if is_driving or reload_timer > 0.0:
		return
	if equipped_weapon != "pistol" and equipped_weapon != "m4":
		equip_weapon("pistol")
	if equipped_weapon == "m4":
		if m4_mag >= m4_mag_size or m4_reserve <= 0:
			return
		reload_timer = 1.45
		if has_node("/root/AudioMgr"):
			get_node("/root/AudioMgr").play_sfx("reload", -2.0)
		_show_toast("Reloading...", 1.45)
		return
	if ammo_mag >= mag_size or ammo_reserve <= 0:
		return
	reload_timer = 1.3
	if has_node("/root/AudioMgr"):
		get_node("/root/AudioMgr").play_sfx("reload", -2.0)
	_show_toast("Reloading...", 1.3)


func get_nearest_loot() -> Node3D:
	var best: Node3D = null
	var best_dist := 4.2
	for node in get_tree().get_nodes_in_group("br_loot"):
		if node is Node3D and is_instance_valid(node):
			var d := global_position.distance_to(node.global_position)
			if d < best_dist:
				best_dist = d
				best = node
	return best


func get_nearest_car() -> Node3D:
	var best: Node3D = null
	var best_dist := 8.0
	for c in get_tree().get_nodes_in_group("drivable_car"):
		if c is Node3D:
			var d := global_position.distance_to(c.global_position)
			if d < best_dist:
				best_dist = d
				best = c
	return best


func pickup_nearest_loot() -> bool:
	var item := get_nearest_loot()
	if not item:
		return false
	var ltype: String = str(item.get_meta("loot_type", ""))
	var llabel: String = str(item.get_meta("loot_label", "Item"))
	var amt: int = int(item.get_meta("loot_amount", 1))
	match ltype:
		"medkit":
			medkit_count += amt
		"drink":
			drink_count += amt
		"grenade":
			grenade_count += amt
		"gloo_wall":
			gloo_wall_count += amt
		"ammo":
			ammo_reserve += int(amt * 0.5)
			m4_reserve += amt
		"supply_box":
			medkit_count += 1
			drink_count += 1
			ammo_reserve += 10
			m4_reserve += 18
		"m4":
			has_m4 = true
			m4_reserve += 30
			equip_weapon("m4")
		"katana":
			has_katana = true
			equip_weapon("katana")
		"pistol":
			ammo_reserve += 12
			equip_weapon("pistol")
	item.queue_free()
	_show_toast("Picked up %s (+%d)" % [llabel, amt])
	return true


func throw_grenade() -> void:
	if is_driving:
		return
	if grenade_count <= 0:
		_show_toast("No Grenades left")
		return
	_cancel_heal()
	grenade_count -= 1
	_aim_face_timer = 0.8

	var aim_dir := -_camera.global_transform.basis.z
	var start_pos := _cam_pivot.global_position + aim_dir * 0.7 + Vector3.UP * 0.15
	var g := Node3D.new()
	var grn_ps := load("res://assets/props/prop_grenade.glb") as PackedScene
	if grn_ps:
		var gm_inst := grn_ps.instantiate() as Node3D
		gm_inst.scale = Vector3.ONE * 1.3
		g.add_child(gm_inst)
	else:
		var gm_mi := MeshInstance3D.new()
		var sm := SphereMesh.new()
		sm.radius = 0.13
		sm.height = 0.26
		gm_mi.mesh = sm
		g.add_child(gm_mi)
	var trail_l := OmniLight3D.new()
	trail_l.light_color = Color(1.0, 0.35, 0.1)
	trail_l.light_energy = 1.8
	trail_l.omni_range = 3.5
	g.add_child(trail_l)
	var world_root := get_tree().current_scene if get_tree().current_scene else get_tree().root
	world_root.add_child(g)
	g.global_position = start_pos

	var vel := aim_dir * 20.0 + Vector3.UP * 6.5
	var fuse := 1.9
	var st := {"pos": start_pos, "vel": vel, "fuse": fuse}
	var timer := Timer.new()
	timer.wait_time = 0.02
	timer.autostart = true
	g.add_child(timer)
	timer.timeout.connect(func():
		var dt := 0.02
		st["fuse"] -= dt
		st["vel"].y -= 20.0 * dt
		st["pos"] += st["vel"] * dt
		var fh := TerrainData.get_height(st["pos"].x, st["pos"].z) + 0.13
		if st["pos"].y < fh:
			st["pos"].y = fh
			st["vel"].y = absf(st["vel"].y) * 0.42
			st["vel"].x *= 0.65
			st["vel"].z *= 0.65
		g.global_position = st["pos"]
		g.rotate_x(dt * 9.0)
		g.rotate_y(dt * 7.5)
		if st["fuse"] <= 0.0:
			timer.stop()
			_spawn_explosion(st["pos"])
			g.queue_free()
	)
	_show_toast("Frag Grenade thrown!")


func _spawn_explosion(pos: Vector3) -> void:
	var world_root := get_tree().current_scene if get_tree().current_scene else get_tree().root
	CinematicVFX.spawn_explosion_vfx(world_root, pos, 4.6)
	if has_node("/root/AudioMgr"):
		get_node("/root/AudioMgr").play_sfx("explosion", 0.0)

	for bot in get_tree().get_nodes_in_group("bots"):
		if bot is Node3D and not bool(bot.get("is_dead")):
			var d := (bot as Node3D).global_position.distance_to(pos)
			if d <= 9.5 and bot.has_method("take_damage"):
				var splash := maxf(20.0, (1.0 - d / 9.5) * 95.0)
				bot.take_damage(splash, self)
				hitmarker_timer = 0.26

	for car in get_tree().get_nodes_in_group("drivable_car"):
		if car is Node3D and not bool(car.get("is_destroyed")):
			var dc := (car as Node3D).global_position.distance_to(pos)
			if dc <= 9.5 and car.has_method("take_damage"):
				car.take_damage(maxf(35.0, (1.0 - dc / 9.5) * 145.0), self)
				hitmarker_timer = 0.26


func deploy_gloo_wall() -> void:
	if is_driving:
		return
	if gloo_wall_count <= 0:
		_show_toast("No Gloo Walls left")
		return
	_cancel_heal()
	gloo_wall_count -= 1

	var fwd := Vector3(-sin(_yaw), 0.0, -cos(_yaw)).normalized()
	var pos := global_position + fwd * 3.0
	pos.y = TerrainData.get_height(pos.x, pos.z)
	if has_node("/root/AudioMgr"):
		get_node("/root/AudioMgr").play_sfx("gloo_wall", -1.5)
	var wr := get_tree().current_scene if get_tree().current_scene else get_tree().root
	CinematicVFX.spawn_gloo_deploy_vfx(wr, pos)

	var wall := StaticBody3D.new()
	wall.collision_layer = 1
	wall.position = pos
	wall.rotation.y = _yaw

	var col := CollisionShape3D.new()
	var box_col := BoxShape3D.new()
	box_col.size = Vector3(3.8, 2.4, 0.35)
	col.shape = box_col
	col.position.y = 1.2
	wall.add_child(col)

	var mi := MeshInstance3D.new()
	var bm := BoxMesh.new()
	bm.size = Vector3(3.8, 2.4, 0.28)
	var mat := StandardMaterial3D.new()
	mat.albedo_color = Color(0.14, 0.78, 0.96, 0.78)
	mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	mat.emission_enabled = true
	mat.emission = Color(0.10, 0.68, 1.0)
	mat.emission_energy_multiplier = 1.65
	mat.roughness = 0.18
	mi.mesh = bm
	mi.material_override = mat
	mi.position.y = 1.2
	wall.add_child(mi)

	# Glowing energy frame pillars on Gloo Wall edges
	for sx in [-1.88, 1.88]:
		var post := MeshInstance3D.new()
		var pm := BoxMesh.new()
		pm.size = Vector3(0.14, 2.48, 0.36)
		var pmat := StandardMaterial3D.new()
		pmat.albedo_color = Color(0.10, 0.14, 0.18)
		pmat.emission_enabled = true
		pmat.emission = Color(0.25, 0.92, 1.0)
		pmat.emission_energy_multiplier = 2.0
		post.mesh = pm
		post.material_override = pmat
		post.position = Vector3(sx, 1.24, 0.0)
		wall.add_child(post)

	wall.scale = Vector3(0.15, 0.05, 1.0)
	var world_root := get_tree().current_scene if get_tree().current_scene else get_tree().root
	world_root.add_child(wall)
	var tw := world_root.create_tween()
	tw.tween_property(wall, "scale", Vector3.ONE, 0.22).set_trans(Tween.TRANS_BACK).set_ease(Tween.EASE_OUT)
	get_tree().create_timer(18.0).timeout.connect(wall.queue_free)
	_show_toast("Gloo Wall deployed!")


func _update_character_animation(wish_dir: Vector3, move_ratio: float, is_sprinting: bool, in_air: bool) -> void:
	_sync_weapon_visibility()
	if is_instance_valid(_weapon_socket):
		var hiding_weapon := (drop_phase != "landed") or (emote_timer > 0.0 and move_ratio < 0.08 and _aim_face_timer <= 0.0)
		_weapon_socket.visible = not hiding_weapon
	if is_instance_valid(_weapon_socket) and is_instance_valid(_pistol_attachment):
		var inv_w := 1.0 / maxf(_pistol_attachment.global_transform.basis.x.length(), 0.0001)
		_weapon_socket.position = Vector3(0.0, -_recoil_kick * 0.06 * inv_w, 0.0)

	if not _anim_player:
		return

	if melee_timer > 0.0:
		if _anim_player.has_animation("katana_slash_pro"):
			_play_anim("katana_slash_pro", 0.06, 1.15)
		else:
			_play_anim("katana_slash", 0.06, 1.15)
		return

	if reload_timer > 0.0 and _anim_player.has_animation("rifle_reload"):
		_play_anim("rifle_reload", 0.12, 1.15)
		return

	if heal_action == "medkit" and _anim_player.has_animation("medkit_heal"):
		_play_anim("medkit_heal", 0.14, 1.0)
		return

	if heal_action == "drink" and _anim_player.has_animation("drink_heal"):
		_play_anim("drink_heal", 0.14, 1.0)
		return

	if emote_timer > 0.0 and move_ratio < 0.08 and _aim_face_timer <= 0.0:
		if _anim_player.has_animation(_active_emote):
			_play_anim(_active_emote, 0.14, 1.0)
			return

	var horiz_spd := Vector2(velocity.x, velocity.z).length()
	var walk_anim_spd := clampf(horiz_spd / maxf(walk_speed, 0.1), 0.72, 1.15)
	var run_anim_spd := clampf(horiz_spd / maxf(sprint_speed, 0.1), 0.82, 1.12)

	if stance == "prone":
		if move_ratio > 0.08:
			_play_anim("prone_crawl", 0.16, clampf(horiz_spd / maxf(prone_speed, 0.1), 0.78, 1.08))
		elif (_aim_face_timer > 0.0 or touch_fire_held) and _anim_player.has_animation("prone_shoot"):
			_play_anim("prone_shoot", 0.16, 1.0)
		else:
			_play_anim("prone_idle", 0.20, 1.0)
		return

	if stance == "crouch":
		if move_ratio > 0.08:
			_play_anim("crouch_walk", 0.15, clampf(horiz_spd / maxf(crouch_speed, 0.1), 0.78, 1.10))
		elif (is_ads or _aim_face_timer > 0.0 or touch_fire_held) and _anim_player.has_animation("crouch_shoot"):
			_play_anim("crouch_shoot", 0.15, 1.0)
		elif equipped_weapon == "unarmed" and _anim_player.has_animation("crouch_unarmed_idle"):
			_play_anim("crouch_unarmed_idle", 0.18, 1.0)
		else:
			_play_anim("crouch_idle", 0.18, 1.0)
		return

	if equipped_weapon != "pistol" and equipped_weapon != "m4":
		if in_air:
			_play_anim("unarmed_jump", 0.10, 1.0)
		elif move_ratio < 0.08:
			if equipped_weapon == "katana":
				var kanim := "pan_ready_pro" if _melee_gun_id == "pan" else "katana_ready_pro"
				if _anim_player.has_animation(kanim):
					_play_anim(kanim, 0.16, 1.0)
				elif _anim_player.has_animation("katana_ready"):
					_play_anim("katana_ready", 0.16, 1.0)
			else:
				_play_anim("unarmed_idle", 0.22, 1.0)
		elif is_sprinting:
			_play_anim("unarmed_run", 0.12, run_anim_spd)
		elif equipped_weapon == "katana" and _anim_player.has_animation("katana_walk"):
			_play_anim("katana_walk", 0.15, walk_anim_spd)
		else:
			_play_anim("unarmed_walk", 0.16, walk_anim_spd)
		return

	if in_air:
		if equipped_weapon == "m4" and _anim_player.has_animation("rifle_jump"):
			_play_anim("rifle_jump", 0.10, 1.0)
		else:
			_play_anim("pistol_jump", 0.10, 1.0)
		return
	if move_ratio < 0.08:
		if equipped_weapon == "m4":
			if (_aim_face_timer > 0.0 or touch_fire_held) and _anim_player.has_animation("rifle_fire"):
				_play_anim("rifle_fire", 0.10, 1.0)
			elif is_ads and _anim_player.has_animation("rifle_aim_pro"):
				_play_anim("rifle_aim_pro", 0.14, 1.0)
			elif _anim_player.has_animation("lobby_rifle_pro"):
				_play_anim("lobby_rifle_pro", 0.18, 1.0)
			elif _anim_player.has_animation("rifle_aim_pro"):
				_play_anim("rifle_aim_pro", 0.14, 1.0)
		else:
			if (_aim_face_timer > 0.0 or touch_fire_held or is_ads) and _anim_player.has_animation("pistol_aim_pro"):
				_play_anim("pistol_aim_pro", 0.14, 1.0)
			else:
				_play_anim("pistol_idle", 0.18, 1.0)
		return

	var char_fwd := -_model_root.global_transform.basis.z
	char_fwd.y = 0.0
	char_fwd = char_fwd.normalized() if char_fwd.length() > 0.01 else Vector3.FORWARD
	var char_right := _model_root.global_transform.basis.x
	char_right.y = 0.0
	char_right = char_right.normalized() if char_right.length() > 0.01 else Vector3.RIGHT

	var fwd_dot := wish_dir.dot(char_fwd)
	var right_dot := wish_dir.dot(char_right)
	var is_rifle := (equipped_weapon == "m4")

	if absf(right_dot) > absf(fwd_dot) * 1.10:
		var s_anim := ("rifle_strafe_right" if right_dot >= 0.0 else "rifle_strafe_left") if is_rifle else ("pistol_strafe_right" if right_dot >= 0.0 else "pistol_strafe_left")
		if _anim_player.has_animation(s_anim):
			_play_anim(s_anim, 0.12, walk_anim_spd)
		else:
			_play_anim("pistol_strafe_right" if right_dot >= 0.0 else "pistol_strafe_left", 0.12, walk_anim_spd)
	elif fwd_dot < -0.35:
		if is_rifle and is_sprinting and _anim_player.has_animation("rifle_run_backward"):
			_play_anim("rifle_run_backward", 0.14, run_anim_spd)
		else:
			_play_anim("pistol_run_backward" if is_sprinting else "pistol_walk_backward", 0.14, run_anim_spd if is_sprinting else walk_anim_spd)
	elif is_sprinting:
		if is_rifle and _anim_player.has_animation("rifle_run_pro"):
			_play_anim("rifle_run_pro", 0.12, run_anim_spd)
		else:
			_play_anim("pistol_run", 0.12, run_anim_spd)
	else:
		if is_rifle and _anim_player.has_animation("rifle_walk"):
			_play_anim("rifle_walk", 0.14, walk_anim_spd)
		else:
			_play_anim("pistol_walk", 0.14, walk_anim_spd)


func _unhandled_input(event: InputEvent) -> void:
	if is_driving:
		return

	if event is InputEventMouseMotion and Input.get_mouse_mode() == Input.MOUSE_MODE_CAPTURED:
		_yaw -= event.relative.x * mouse_sensitivity
		_pitch = clampf(_pitch - event.relative.y * mouse_sensitivity, -1.20, 0.85)
	elif event is InputEventMouseButton:
		if event.button_index == MOUSE_BUTTON_RIGHT and event.pressed:
			if Input.get_mouse_mode() == Input.MOUSE_MODE_CAPTURED:
				Input.set_mouse_mode(Input.MOUSE_MODE_VISIBLE)
			else:
				Input.set_mouse_mode(Input.MOUSE_MODE_CAPTURED)

	if event.is_action_pressed("toggle_fly"):
		toggle_fly_mode()
	elif event.is_action_pressed("interact"):
		if not pickup_nearest_loot():
			try_toggle_car()
	elif event.is_action_pressed("fire"):
		if (event is InputEventKey) or (Input.get_mouse_mode() == Input.MOUSE_MODE_CAPTURED):
			fire_pistol()
	elif event is InputEventKey and event.pressed and not event.echo:
		match event.keycode:
			KEY_1:
				equip_weapon("unarmed")
			KEY_2:
				equip_weapon("pistol")
			KEY_3:
				equip_weapon("m4")
			KEY_4:
				equip_weapon("katana")
			KEY_5:
				use_medkit()
			KEY_6:
				use_drink()
			KEY_C:
				toggle_crouch()
			KEY_Z:
				toggle_prone()
			KEY_R:
				reload_pistol()
			KEY_G:
				throw_grenade()
			KEY_Q:
				deploy_gloo_wall()
			KEY_B:
				toggle_ads()
			KEY_H:
				equip_weapon("unarmed")


func add_touch_look(delta_xy: Vector2) -> void:
	_yaw -= delta_xy.x * touch_look_sensitivity
	_pitch = clampf(_pitch - delta_xy.y * touch_look_sensitivity, -1.20, 0.85)


func toggle_fly_mode() -> void:
	if is_driving:
		return
	if drop_phase != "landed":
		_finish_landing(true)
	is_flying = not is_flying
	velocity = Vector3.ZERO


func try_toggle_car() -> void:
	if drop_phase != "landed":
		return
	if is_driving and active_car:
		is_driving = false
		active_car.set_driver(null)
		var exit_pos := active_car.global_position + active_car.global_transform.basis.x * 2.8
		exit_pos.y = maxf(exit_pos.y, TerrainData.get_height(exit_pos.x, exit_pos.z) + 0.4)
		global_position = exit_pos
		if _col_shape:
			_col_shape.disabled = false
		visible = true
		_camera.current = true
		return

	var nearest_car := get_nearest_car()
	if nearest_car:
		is_driving = true
		is_flying = false
		is_ads = false
		stance = "stand"
		_apply_stance_collider(true)
		_cancel_heal()
		active_car = nearest_car
		if _col_shape:
			_col_shape.disabled = true
		visible = false
		nearest_car.set_driver(self)


func trigger_jump() -> void:
	if drop_phase == "plane":
		jump_from_plane()
		return
	if drop_phase == "skydive":
		open_parachute()
		return
	if drop_phase == "parachute":
		return
	if is_driving or is_flying:
		return
	if stance != "stand":
		set_stance("stand")
		return
	var near_ground := is_on_floor() or (global_position.y <= TerrainData.get_height(global_position.x, global_position.z) + 0.25)
	if near_ground:
		velocity.y = jump_velocity


func fire_pistol() -> void:
	if drop_phase != "landed" or is_driving or _fire_cooldown > 0.0:
		return
	_cancel_heal()

	if equipped_weapon == "katana":
		_fire_cooldown = 0.45
		melee_timer = 0.45
		_aim_face_timer = 0.65
		if has_node("/root/AudioMgr"):
			get_node("/root/AudioMgr").play_sfx("katana_swing", -1.5)
		var fwd_dir := -_cam_pivot.global_transform.basis.z
		fwd_dir.y = 0.0
		fwd_dir = fwd_dir.normalized()
		for bot in get_tree().get_nodes_in_group("bots"):
			if bot is Node3D and not bool(bot.get("is_dead")):
				var delta_b := (bot as Node3D).global_position - global_position
				delta_b.y = 0.0
				if delta_b.length() <= 3.3 and (delta_b.length() < 0.8 or delta_b.normalized().dot(fwd_dir) > 0.25):
					if bot.has_method("take_damage"):
						bot.take_damage(56.0, self)
						hitmarker_timer = 0.22
						if has_node("/root/AudioMgr"):
							get_node("/root/AudioMgr").play_sfx("hit_marker", -1.5)
						var wr_m := get_tree().current_scene if get_tree().current_scene else get_tree().root
						CinematicVFX.spawn_impact_vfx(wr_m, (bot as Node3D).global_position + Vector3(0.0, 1.15, 0.0), -fwd_dir, true, false)
		return

	if equipped_weapon != "pistol" and equipped_weapon != "m4":
		equip_weapon("pistol")

	if reload_timer > 0.0:
		return
	var is_rifle := (equipped_weapon == "m4")
	var base_dmg := _primary_dmg if is_rifle else _pistol_dmg
	var fire_rate := _primary_rate if is_rifle else _pistol_rate
	var max_rng := _primary_range if is_rifle else _pistol_range
	var sfx_key := _primary_sfx if is_rifle else _pistol_sfx
	if is_rifle:
		if m4_mag <= 0:
			reload_pistol()
			return
		m4_mag -= 1
		_fire_cooldown = fire_rate
	else:
		if ammo_mag <= 0:
			reload_pistol()
			return
		ammo_mag -= 1
		_fire_cooldown = fire_rate
	if has_node("/root/AudioMgr"):
		get_node("/root/AudioMgr").play_sfx(sfx_key, -1.0, 0.05)
	_recoil_kick = 0.65 if is_rifle else 0.90
	_muzzle_timer = 0.06
	_aim_face_timer = 0.28
	if is_instance_valid(_model_root):
		_model_root.rotation.y = _yaw
	_muzzle_flash.light_energy = 5.5
	_muzzle_mesh.visible = true

	var space := get_world_3d().direct_space_state
	var cam_dir := -_camera.global_transform.basis.z
	var start_skip := maxf(0.0, _spring_arm.spring_length - 0.15)
	var origin := _camera.global_position + cam_dir * start_skip
	var dir := cam_dir
	# Soft Free Fire Aim-Assist within tight 3.5-deg cone when enemy is in crosshair
	if is_instance_valid(_aim_assist_bot) and not bool(_aim_assist_bot.get("is_dead")):
		dir = (_aim_assist_point - origin).normalized()
	var query := PhysicsRayQueryParameters3D.create(origin, origin + dir * max_rng)
	query.exclude = [self]
	var hit := space.intersect_ray(query)
	if hit.is_empty() and is_instance_valid(_aim_assist_bot) and not bool(_aim_assist_bot.get("is_dead")):
		hit = {"position": _aim_assist_point, "collider": _aim_assist_bot, "normal": -dir}

	var end_pos: Vector3 = hit["position"] if not hit.is_empty() else (origin + dir * max_rng)
	var hand_height := 1.40 if stance == "stand" else (0.94 if stance == "crouch" else 0.42)
	var aim_basis := Basis(Vector3.UP, _yaw)
	var start_pos := global_position + aim_basis * Vector3(0.24, hand_height, -0.58)
	var active_vis: Node3D = _m4_visual if is_rifle else _pistol_visual
	if is_instance_valid(active_vis):
		var mz_node := active_vis.find_child("Muzzle", true, false) as Node3D
		if mz_node and mz_node.global_position.distance_to(global_position) < 2.5:
			start_pos = mz_node.global_position
			_muzzle_flash.global_position = start_pos
			_muzzle_mesh.global_position = start_pos
	elif is_instance_valid(_muzzle_mesh) and absf(angle_difference(_model_root.rotation.y, _yaw)) < 0.25:
		var mpos := _muzzle_mesh.global_position
		if mpos.distance_to(global_position) < 2.2:
			start_pos = mpos

	var world_root := get_tree().current_scene if get_tree().current_scene else get_tree().root
	var tracer_col := Color(1.0, 0.88, 0.35) if sfx_key != "fire_launcher" else Color(1.0, 0.42, 0.15)
	CinematicVFX.spawn_muzzle_flash_vfx(world_root, start_pos, (end_pos - start_pos).normalized(), tracer_col)
	if start_pos.distance_to(end_pos) > 0.25:
		CinematicVFX.spawn_bullet_tracer(world_root, start_pos, end_pos, tracer_col)

	if not hit.is_empty():
		var col_obj = hit.get("collider")
		var hit_target := false
		var is_head := false
		if col_obj and col_obj.has_method("take_damage"):
			var is_bot: bool = (col_obj is Node) and (col_obj as Node).is_in_group("bots")
			is_head = is_bot and (end_pos.y > (col_obj as Node3D).global_position.y + 1.25)
			var dmg := base_dmg * (1.85 if is_head else 1.0)
			col_obj.take_damage(dmg, self)
			hitmarker_timer = 0.24
			hit_target = true
			if has_node("/root/AudioMgr"):
				get_node("/root/AudioMgr").play_sfx("headshot" if is_head else "hit_marker", 0.0 if is_head else -2.0)
			if is_head:
				_show_toast("HEADSHOT! (-%d)" % int(dmg), 0.9)
		var hit_nrm: Vector3 = hit.get("normal", Vector3.UP)
		CinematicVFX.spawn_impact_vfx(world_root, end_pos, hit_nrm, hit_target, is_head)
		if _primary_sfx == "fire_launcher" and is_rifle:
			_spawn_explosion(end_pos)

	if is_rifle and m4_mag == 0 and m4_reserve > 0:
		reload_pistol()
	elif (not is_rifle) and ammo_mag == 0 and ammo_reserve > 0:
		reload_pistol()


func _physics_process(delta: float) -> void:
	if _toast_timer > 0.0:
		_toast_timer -= delta
		if _toast_timer <= 0.0:
			status_toast = ""
	if _fire_cooldown > 0.0:
		_fire_cooldown = maxf(0.0, _fire_cooldown - delta)
	if melee_timer > 0.0:
		melee_timer = maxf(0.0, melee_timer - delta)
	if emote_timer > 0.0:
		emote_timer = maxf(0.0, emote_timer - delta)
	if hitmarker_timer > 0.0:
		hitmarker_timer = maxf(0.0, hitmarker_timer - delta)
	if damage_flash_timer > 0.0:
		damage_flash_timer = maxf(0.0, damage_flash_timer - delta)
	if _aim_face_timer > 0.0:
		_aim_face_timer = maxf(0.0, _aim_face_timer - delta)
	if _muzzle_timer > 0.0:
		_muzzle_timer -= delta
		if _muzzle_timer <= 0.0:
			_muzzle_flash.light_energy = 0.0
			_muzzle_mesh.visible = false
	if _recoil_kick > 0.0:
		_recoil_kick = maxf(0.0, _recoil_kick - delta * 7.5)

	# Reload timer
	if reload_timer > 0.0:
		reload_timer -= delta
		if reload_timer <= 0.0:
			reload_timer = 0.0
			if equipped_weapon == "m4":
				var need_m := m4_mag_size - m4_mag
				var take_m := mini(need_m, m4_reserve)
				m4_mag += take_m
				m4_reserve -= take_m
			else:
				var need := mag_size - ammo_mag
				var take := mini(need, ammo_reserve)
				ammo_mag += take
				ammo_reserve -= take
			_show_toast("Reloaded")

	# Healing / Drink cast timer
	if heal_timer > 0.0:
		heal_timer -= delta
		if heal_timer <= 0.0:
			if heal_action == "medkit" and medkit_count > 0:
				medkit_count -= 1
				hp = minf(max_hp, hp + 75.0)
				_show_toast("Medkit applied (+75 HP)")
			elif heal_action == "drink" and drink_count > 0:
				drink_count -= 1
				ep = minf(max_ep, ep + 40.0)
				hp = minf(max_hp, hp + 10.0)
				_show_toast("Energy Drink (+40 EP)")
			heal_action = ""
			heal_timer = 0.0
			heal_duration = 0.0

	# Passive EP -> HP regeneration
	if ep > 0.0 and hp < max_hp:
		var tick_ep := minf(ep, 2.0 * delta)
		ep -= tick_ep
		hp = minf(max_hp, hp + tick_ep * 1.4)

	if is_driving:
		return

	# Continue flying C-130 across the island and spin propellers
	if is_instance_valid(_drop_plane) and _drop_plane.visible:
		_plane_progress += (_plane_speed * delta) / _plane_total_dist
		for prop in _plane_props:
			if is_instance_valid(prop):
				prop.rotate_object_local(Vector3.UP, delta * 26.0)
		if _plane_progress >= 1.15:
			_drop_plane.visible = false
		else:
			_drop_plane.global_position = _plane_start.lerp(_plane_end, _plane_progress)
			if drop_phase == "plane" and _plane_progress >= 0.92:
				jump_from_plane()

	# Support hold-to-fire for touch fire button & captured mouse left-click (full-auto on M4A1)
	if drop_phase == "landed" and not is_flying and (touch_fire_held or (Input.get_mouse_mode() == Input.MOUSE_MODE_CAPTURED and Input.is_action_pressed("fire"))):
		if _fire_cooldown <= 0.0 and reload_timer <= 0.0:
			fire_pistol()

	if drop_phase == "plane":
		if is_instance_valid(_drop_plane):
			global_position = _drop_plane.global_position
		_cam_pivot.position.y = 0.0
		_camera.fov = lerpf(_camera.fov, 64.0, delta * 8.0)
		_spring_arm.spring_length = lerpf(_spring_arm.spring_length, 28.0, delta * 8.0)
		_cam_pivot.rotation = Vector3(_pitch, _yaw, 0.0)
		if Input.is_action_just_pressed("jump"):
			jump_from_plane()
		return

	if drop_phase == "skydive" or drop_phase == "parachute":
		_drop_time += delta
		var kb_drop := Input.get_vector("move_left", "move_right", "move_forward", "move_backward")
		var move_drop := kb_drop + touch_move_vec
		if move_drop.length() > 1.0:
			move_drop = move_drop.normalized()

		if drop_phase == "skydive" and Input.is_action_just_pressed("jump"):
			open_parachute()

		_cam_pivot.position.y = lerpf(_cam_pivot.position.y, 1.35, delta * 8.0)
		_camera.fov = lerpf(_camera.fov, 66.0 if drop_phase == "skydive" else 60.0, delta * 6.0)
		_spring_arm.spring_length = lerpf(_spring_arm.spring_length, 4.5 if drop_phase == "skydive" else 5.8, delta * 6.0)
		_cam_pivot.rotation = Vector3(_pitch, _yaw, 0.0)

		var d_fwd := -_cam_pivot.global_transform.basis.z
		d_fwd.y = 0.0
		d_fwd = d_fwd.normalized() if d_fwd.length() > 0.01 else Vector3.FORWARD
		var d_right := _cam_pivot.global_transform.basis.x
		d_right.y = 0.0
		d_right = d_right.normalized() if d_right.length() > 0.01 else Vector3.RIGHT
		var wish_drop := (d_right * move_drop.x + d_fwd * (-move_drop.y))
		var h_spd := 27.0 if drop_phase == "skydive" else 17.5
		if wish_drop.length() > 0.05:
			var wn := wish_drop.normalized()
			var mag := minf(1.0, wish_drop.length())
			velocity.x = lerpf(velocity.x, wn.x * h_spd * mag, delta * 4.2)
			velocity.z = lerpf(velocity.z, wn.z * h_spd * mag, delta * 4.2)
			_model_root.rotation.y = lerp_angle(_model_root.rotation.y, atan2(-wn.x, -wn.z), delta * 6.0)
		else:
			velocity.x = lerpf(velocity.x, 0.0, delta * 2.5)
			velocity.z = lerpf(velocity.z, 0.0, delta * 2.5)
			_model_root.rotation.y = lerp_angle(_model_root.rotation.y, _yaw, delta * 4.0)

		if drop_phase == "skydive":
			var dive_boost := maxf(0.0, -move_drop.y) * 10.0
			velocity.y = lerpf(velocity.y, -(28.0 + dive_boost), delta * 3.5)
			if is_instance_valid(_model_root):
				_model_root.rotation.x = lerpf(_model_root.rotation.x, -0.45, delta * 5.0)
				_model_root.rotation.z = lerpf(_model_root.rotation.z, -move_drop.x * 0.25, delta * 5.0)
			if _anim_player:
				_play_anim("skydive_freefall" if _anim_player.has_animation("skydive_freefall") else "unarmed_jump", 0.12, 1.0)
		else:
			velocity.y = lerpf(velocity.y, -10.5, delta * 4.5)
			if is_instance_valid(_model_root):
				_model_root.rotation.x = lerpf(_model_root.rotation.x, move_drop.y * 0.14, delta * 4.0)
				_model_root.rotation.z = lerpf(_model_root.rotation.z, -move_drop.x * 0.22 + sin(_drop_time * 2.2) * 0.04, delta * 4.0)
			if _anim_player:
				_play_anim("parachute_hang" if _anim_player.has_animation("parachute_hang") else "unarmed_jump", 0.18, 0.85)

		move_and_slide()
		var ground_y := TerrainData.get_height(global_position.x, global_position.z)
		var agl := global_position.y - ground_y
		if drop_phase == "skydive" and agl <= 68.0:
			open_parachute()
		elif is_on_floor() or global_position.y <= ground_y + 0.35:
			global_position.y = maxf(global_position.y, ground_y)
			_finish_landing()
		return

	# Smooth camera height + prone floor hug + ADS / Sprint dynamic FOV & shoulder aim
	if is_instance_valid(_model_root):
		var target_model_y := -0.04 if stance == "prone" else 0.0
		_model_root.position.y = lerpf(_model_root.position.y, target_model_y, delta * 12.0)
	var target_cam_y := 1.58 if stance == "stand" else (1.06 if stance == "crouch" else 0.50)
	_cam_pivot.position.y = lerpf(_cam_pivot.position.y, target_cam_y, delta * 12.0)
	_cam_pivot.rotation = Vector3(_pitch, _yaw, 0.0)

	var kb_vec := Input.get_vector("move_left", "move_right", "move_forward", "move_backward")
	var move_2d := kb_vec + touch_move_vec
	if move_2d.length() > 1.0:
		move_2d = move_2d.normalized()

	# Pulling joystick back cancels Auto-Sprint immediately (Free Fire / PUBG rule)
	if move_2d.y > 0.35 or kb_vec.y > 0.35:
		auto_sprint = false

	var is_aim_combat := is_ads or _aim_face_timer > 0.0 or touch_fire_held
	if (auto_sprint or touch_sprint_lock) and move_2d.length() < 0.08 and not is_aim_combat and heal_action == "":
		move_2d = Vector2(0.0, -1.0)

	var joy_fwd_sprint := (-move_2d.y > 0.78 and absf(move_2d.x) < 0.72)
	var wants_sprint := (Input.is_action_pressed("sprint") or touch_sprint or touch_sprint_lock or auto_sprint or joy_fwd_sprint) and not is_aim_combat and heal_action == ""
	if wants_sprint and stance != "stand" and move_2d.length() > 0.35:
		set_stance("stand")
	var is_sprinting := wants_sprint and stance == "stand" and move_2d.length() > 0.15

	var tgt_fov := 38.0 if is_ads else (66.0 if is_sprinting else 58.0)
	var tgt_len := 1.85 if is_ads else (3.35 if is_sprinting else 3.05)
	_camera.fov = lerpf(_camera.fov, tgt_fov, delta * 12.0)
	_spring_arm.spring_length = lerpf(_spring_arm.spring_length, tgt_len, delta * 12.0)
	_spring_arm.position.x = lerpf(_spring_arm.position.x, 0.56 if is_ads else 0.44, delta * 12.0)
	_update_crosshair_aim()

	if is_flying:
		var cam_basis := _cam_pivot.global_transform.basis
		var fwd := -cam_basis.z
		var right := cam_basis.x
		var move_dir := (right * move_2d.x + fwd * (-move_2d.y))
		if Input.is_action_pressed("jump"):
			move_dir.y += 1.0
		var spd := fly_fast_speed if is_sprinting else fly_speed
		velocity = move_dir.normalized() * spd if move_dir.length() > 0.05 else Vector3.ZERO
		global_position += velocity * delta
		var min_fly_y := TerrainData.get_height(global_position.x, global_position.z) + 2.2
		if global_position.y < min_fly_y:
			global_position.y = min_fly_y
		_model_root.rotation.y = lerp_angle(_model_root.rotation.y, _yaw, delta * 10.0)
		_update_character_animation(Vector3.ZERO, 0.0, false, true)
		return

	var floor_h := TerrainData.get_height(global_position.x, global_position.z)
	var grounded := is_on_floor() or (global_position.y <= floor_h + 0.15 and velocity.y <= 0.1)

	if not is_on_floor():
		velocity.y -= 20.0 * delta
	if grounded and Input.is_action_just_pressed("jump"):
		if stance != "stand":
			set_stance("stand")
		else:
			velocity.y = jump_velocity
			grounded = false

	var cam_fwd := -_cam_pivot.global_transform.basis.z
	cam_fwd.y = 0.0
	cam_fwd = cam_fwd.normalized()
	var cam_right := _cam_pivot.global_transform.basis.x
	cam_right.y = 0.0
	cam_right = cam_right.normalized()

	var wish_dir := (cam_right * move_2d.x + cam_fwd * (-move_2d.y))
	var boost_mult := 1.07 if ep > 5.0 else 1.0
	var target_speed := walk_speed
	if stance == "prone":
		target_speed = prone_speed * (0.85 if is_aim_combat else 1.0)
	elif stance == "crouch":
		target_speed = crouch_speed * (0.85 if is_aim_combat else 1.0)
	elif is_ads:
		target_speed = walk_speed * 0.65
	elif _aim_face_timer > 0.0 or touch_fire_held:
		target_speed = walk_speed * 0.82
	elif is_sprinting:
		target_speed = sprint_speed * boost_mult

	var move_ratio := 0.0
	var turn_rate := 24.0 if is_aim_combat else 16.0
	if wish_dir.length() > 0.05:
		var input_mag := minf(1.0, wish_dir.length())
		wish_dir = wish_dir.normalized()
		move_ratio = input_mag
		velocity.x = lerpf(velocity.x, wish_dir.x * target_speed * input_mag, delta * 16.0)
		velocity.z = lerpf(velocity.z, wish_dir.z * target_speed * input_mag, delta * 16.0)
		var target_angle := _yaw if is_aim_combat else atan2(-wish_dir.x, -wish_dir.z)
		_model_root.rotation.y = lerp_angle(_model_root.rotation.y, target_angle, delta * turn_rate)
	else:
		velocity.x = lerpf(velocity.x, 0.0, delta * 18.0)
		velocity.z = lerpf(velocity.z, 0.0, delta * 18.0)
		if is_aim_combat:
			_model_root.rotation.y = lerp_angle(_model_root.rotation.y, _yaw, delta * turn_rate)

	move_and_slide()

	if velocity.y <= 0.1:
		apply_floor_snap()
	floor_h = TerrainData.get_height(global_position.x, global_position.z)
	if global_position.y < floor_h:
		global_position.y = floor_h
		if velocity.y < 0.0:
			velocity.y = 0.0

	var in_air_now := (not is_on_floor()) and (global_position.y > floor_h + 0.65 or velocity.y > 1.5)
	_update_character_animation(wish_dir, move_ratio, is_sprinting, in_air_now)

	# Runtime Dual-Socket LeftHandIK lock + footstep SFX/dust
	if _left_ik is Dictionary and is_instance_valid(_skel):
		var act_vis: Node3D = _m4_visual if equipped_weapon == "m4" else (_pistol_visual if equipped_weapon == "pistol" else null)
		var p_style := _primary_pose if equipped_weapon == "m4" else _pistol_pose
		var want_ik := (
			drop_phase == "landed" and not is_driving and
			reload_timer <= 0.0 and melee_timer <= 0.0 and
			heal_action == "" and emote_timer <= 0.0 and
			(equipped_weapon == "m4" or equipped_weapon == "pistol")
		)
		var w_ik := 1.0 if want_ik else 0.0
		if equipped_weapon == "pistol" and _pistol_pose == "one_hand_aim" and not is_ads and _aim_face_timer <= 0.0:
			w_ik = 0.0
		CharacterAssembler.update_left_hand_ik(_left_ik, _skel, act_vis, p_style, w_ik, delta)

	if drop_phase == "landed" and not is_driving and not in_air_now and move_ratio > 0.18:
		_footstep_timer -= delta
		if _footstep_timer <= 0.0:
			_footstep_timer = 0.28 if is_sprinting else (0.42 if stance == "stand" else 0.54)
			if has_node("/root/AudioMgr"):
				get_node("/root/AudioMgr").play_sfx("footstep", -11.0 if stance != "stand" else -7.5, 0.10)
			if is_sprinting:
				var wr_f := get_tree().current_scene if get_tree().current_scene else get_tree().root
				CinematicVFX.spawn_foot_dust(wr_f, global_position)
	else:
		_footstep_timer = minf(_footstep_timer, 0.12)

	var cam_pos := _camera.global_position
	var cam_floor := TerrainData.get_height(cam_pos.x, cam_pos.z) + 0.45
	if cam_pos.y < cam_floor:
		_camera.global_position.y = cam_floor


func _update_crosshair_aim() -> void:
	enemy_in_crosshair = false
	_aim_assist_bot = null
	if not is_instance_valid(_camera) or not is_instance_valid(_spring_arm):
		return
	var cam_dir := -_camera.global_transform.basis.z
	var start_skip := maxf(0.0, _spring_arm.spring_length - 0.15)
	var origin := _camera.global_position + cam_dir * start_skip
	var space := get_world_3d().direct_space_state
	var q := PhysicsRayQueryParameters3D.create(origin, origin + cam_dir * 160.0)
	q.exclude = [self]
	var hit := space.intersect_ray(q)
	if not hit.is_empty():
		var col = hit.get("collider")
		if col is Node3D and (col as Node).is_in_group("bots") and not bool(col.get("is_dead")):
			enemy_in_crosshair = true
			_aim_assist_bot = col as Node3D
			_aim_assist_point = hit["position"]
			return
	# Soft Free Fire Aim-Assist cone (~3.5 deg)
	var best_dot := 0.9981 # cos(3.5 deg)
	for b in get_tree().get_nodes_in_group("bots"):
		if not (b is Node3D) or bool(b.get("is_dead")) or bool(b.get("is_hibernating")):
			continue
		var bn := b as Node3D
		var aim_p := bn.global_position + Vector3(0.0, 1.15, 0.0)
		var to_b := aim_p - origin
		var d := to_b.length()
		if d < 1.5 or d > 135.0:
			continue
		var dt := cam_dir.dot(to_b / d)
		if dt > best_dot:
			var qlos := PhysicsRayQueryParameters3D.create(origin, aim_p)
			qlos.exclude = [self]
			var hlos := space.intersect_ray(qlos)
			if hlos.is_empty() or hlos.get("collider") == bn:
				best_dot = dt
				enemy_in_crosshair = true
				_aim_assist_bot = bn
				_aim_assist_point = aim_p


func register_kill(victim_name: String) -> void:
	kills += 1
	_show_toast("Eliminated %s! (Kills: %d)" % [victim_name, kills], 2.2)


func take_damage(amount: float, attacker_name: String = "") -> void:
	if is_flying or drop_phase != "landed":
		return
	damage_flash_timer = 0.32
	if ep > 0.0:
		var absorb := minf(ep, amount * 0.30)
		ep -= absorb
		amount -= absorb * 0.6
	hp = maxf(0.0, hp - amount)
	if hp <= 0.0:
		_show_toast("Downed by %s — Redeploying!" % (attacker_name if attacker_name != "" else "Enemy"), 2.6)
		hp = max_hp
		ep = 25.0
		teleport_to(Vector3(34.0, 24.0, 282.0))


func teleport_to(pos: Vector3) -> void:
	if drop_phase != "landed":
		_finish_landing(true)
	if is_driving:
		try_toggle_car()
	var safe_y := TerrainData.get_height(pos.x, pos.z) + 1.2
	global_position = Vector3(pos.x, maxf(pos.y, safe_y), pos.z)
	velocity = Vector3.ZERO


func _find_skeleton(node: Node) -> Skeleton3D:
	if node is Skeleton3D:
		return node
	for c in node.get_children():
		var res := _find_skeleton(c)
		if res:
			return res
	return null
