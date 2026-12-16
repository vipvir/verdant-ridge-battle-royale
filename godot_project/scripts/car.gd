extends CharacterBody3D
## Terrain-conforming Battle Royale car controller with preserved wheel bases, smooth hill climbing,
## Vehicle HP, Engine Smoke/Fire stages, Explosion VFX, Driver Ejection, and Charred Wreck state.

const CinematicVFX := preload("res://scripts/cinematic_vfx.gd")

@export var vehicle_id: String = ""
@export var max_speed: float = 34.0
@export var reverse_speed: float = 14.0
@export var accel: float = 24.0
@export var brake_decel: float = 32.0
@export var turn_rate: float = 2.2

var car_glb_path := "res://assets/free_fire_car.glb"

var hp: float = 240.0
var max_hp: float = 240.0
var is_destroyed: bool = false

var driver: Node3D = null
var _speed: float = 0.0
var _steer_angle: float = 0.0
var _wheel_spin: float = 0.0
var _cam_yaw: float = 0.0
var _cam_pitch: float = -0.20

var _car_root: Node3D
var _wheels_front: Array[Node3D] = []
var _wheels_rear: Array[Node3D] = []
var _wheel_rest: Dictionary = {}
var _cam_pivot: Node3D
var _camera: Camera3D
var _hp_label: Label3D
var _smoke_vfx: Node3D = null
var _fire_vfx: Node3D = null


func _ready() -> void:
	TerrainData.ensure_loaded()
	add_to_group("drivable_car")
	floor_snap_length = 0.65
	floor_max_angle = 0.98
	global_position.y = TerrainData.get_height(global_position.x, global_position.z) + 0.35
	_setup_car_visual()
	_setup_camera()
	_hp_label = Label3D.new()
	_hp_label.billboard = BaseMaterial3D.BILLBOARD_ENABLED
	_hp_label.no_depth_test = true
	_hp_label.font_size = 24
	_hp_label.pixel_size = 0.009
	_hp_label.outline_size = 5
	_hp_label.position = Vector3(0.0, 2.35, 0.0)
	_hp_label.visible = false
	add_child(_hp_label)


func _update_car_label() -> void:
	if not _hp_label:
		return
	if is_destroyed:
		_hp_label.text = "WRECKED VEHICLE"
		_hp_label.modulate = Color(0.55, 0.55, 0.58)
		_hp_label.visible = true
	elif hp < max_hp:
		_hp_label.text = "CAR HP %d / %d" % [int(ceil(hp)), int(max_hp)]
		_hp_label.modulate = Color(1.0, 0.35, 0.20) if hp <= max_hp * 0.3 else Color(1.0, 0.85, 0.35)
		_hp_label.visible = true
	else:
		_hp_label.visible = false


func take_damage(amount: float, attacker: Node = null) -> void:
	if is_destroyed:
		return
	hp = maxf(0.0, hp - amount)
	_update_car_label()

	# Stage 1: Hood smoke at <= 58% HP
	if hp <= max_hp * 0.58 and _smoke_vfx == null and _car_root:
		_smoke_vfx = CinematicVFX.create_fire_smoke_plume(_car_root, Vector3(0.0, 1.1, -1.3), false)

	# Stage 2: Open flames on engine hood at <= 28% HP
	if hp <= max_hp * 0.28 and _fire_vfx == null and _car_root:
		_fire_vfx = CinematicVFX.create_fire_smoke_plume(_car_root, Vector3(0.0, 1.15, -1.25), true)
		if driver and driver.has_method("_show_toast"):
			driver._show_toast("VEHICLE ON FIRE! BAIL OUT!", 2.2)

	if hp <= 0.0:
		_explode_and_wreck(attacker)


func _explode_and_wreck(attacker: Node = null) -> void:
	is_destroyed = true
	_speed = 0.0
	_update_car_label()
	remove_from_group("drivable_car")

	if driver:
		var drv := driver
		if drv.has_method("try_toggle_car"):
			drv.try_toggle_car()
		if drv.has_method("take_damage"):
			drv.take_damage(35.0, "Car Explosion")

	var root := get_tree().current_scene if get_tree().current_scene else get_tree().root
	CinematicVFX.spawn_explosion_vfx(root, global_position + Vector3(0.0, 1.0, 0.0), 5.5)

	# Splash explosion damage to nearby bots & player
	for bot in get_tree().get_nodes_in_group("bots"):
		if bot is Node3D and not bool(bot.get("is_dead")):
			var d := (bot as Node3D).global_position.distance_to(global_position)
			if d <= 10.0 and bot.has_method("take_damage"):
				bot.take_damage(maxf(25.0, (1.0 - d / 10.0) * 140.0), attacker)

	# Charred & deformed burnt wreck visuals
	_apply_burnt_material_recursive(_car_root)
	_car_root.rotation.z = 0.08
	_car_root.position.y = -0.14
	if _fire_vfx == null:
		_fire_vfx = CinematicVFX.create_fire_smoke_plume(_car_root, Vector3(0.0, 1.15, -0.4), true)


func _apply_burnt_material_recursive(node: Node) -> void:
	if node is MeshInstance3D:
		var charred := StandardMaterial3D.new()
		charred.albedo_color = Color(0.09, 0.08, 0.08)
		charred.roughness = 0.96
		charred.metallic = 0.15
		(node as MeshInstance3D).material_override = charred
	for c in node.get_children():
		_apply_burnt_material_recursive(c)


func _setup_car_visual() -> void:
	_car_root = Node3D.new()
	_car_root.name = "CarVisual"
	add_child(_car_root)

	var gs := get_node_or_null("/root/GameState")
	var vid := vehicle_id
	var vskin_id := "classic"
	if vid == "" and gs:
		vid = gs.equipped_vehicle
		vskin_id = gs.equipped_vehicle_skin
	elif vid == "":
		vid = "ff_pickup"

	if gs and (vid in gs.VEHICLES):
		var vspec: Dictionary = gs.VEHICLES[vid]
		car_glb_path = str(vspec["glb"])
		max_speed = float(vspec.get("speed", max_speed))

	var packed := load(car_glb_path) as PackedScene
	if packed:
		var car_pivot := Node3D.new()
		car_pivot.rotation.y = PI
		_car_root.add_child(car_pivot)
		var inst := packed.instantiate() as Node3D
		if vid == "ff_pickup":
			inst.scale = Vector3(1.16, 1.16, 1.16)
		else:
			inst.scale = Vector3(1.10, 1.10, 1.10)
		car_pivot.add_child(inst)
		_find_wheels(inst)
		if gs and (vskin_id in gs.VEHICLE_SKINS):
			var vskin: Dictionary = gs.VEHICLE_SKINS[vskin_id]
			if float(vskin.get("str", 0.0)) > 0.01:
				CharacterAssembler.tint_weapon_node(inst, vskin["accent"], vskin["glow"], float(vskin["str"]))
				var ug := OmniLight3D.new()
				ug.light_color = vskin["glow"]
				ug.light_energy = 1.6
				ug.omni_range = 4.5
				ug.position = Vector3(0.0, 0.25, 0.0)
				_car_root.add_child(ug)
	else:
		var fallback := MeshInstance3D.new()
		var bm := BoxMesh.new()
		bm.size = Vector3(1.9, 1.2, 4.2)
		fallback.mesh = bm
		fallback.position.y = 0.65
		_car_root.add_child(fallback)


func _find_wheels(node: Node) -> void:
	var low := node.name.to_lower()
	if node is Node3D:
		if low == "fl" or low == "fr":
			_wheels_front.append(node)
			_wheel_rest[node] = node.transform.basis
		elif low == "rl" or low == "rr":
			_wheels_rear.append(node)
			_wheel_rest[node] = node.transform.basis
	for c in node.get_children():
		_find_wheels(c)


func _setup_camera() -> void:
	_cam_pivot = Node3D.new()
	_cam_pivot.position = Vector3(0.0, 2.2, 0.0)
	add_child(_cam_pivot)

	var arm := SpringArm3D.new()
	arm.spring_length = 7.6
	arm.margin = 0.3
	arm.collision_mask = 1
	_cam_pivot.add_child(arm)

	_camera = Camera3D.new()
	_camera.fov = 70.0
	_camera.far = 4500.0
	_camera.current = false
	arm.add_child(_camera)


func set_driver(p: Node3D) -> void:
	if is_destroyed:
		return
	driver = p
	if driver:
		_camera.current = true
		_cam_yaw = 0.0
		_cam_pitch = -0.18
	else:
		_camera.current = false


func add_touch_look(delta_xy: Vector2) -> void:
	_cam_yaw -= delta_xy.x * 0.005
	_cam_pitch = clampf(_cam_pitch - delta_xy.y * 0.005, -0.75, 0.25)


func _unhandled_input(event: InputEvent) -> void:
	if driver == null:
		return
	if event is InputEventMouseMotion and Input.get_mouse_mode() == Input.MOUSE_MODE_CAPTURED:
		_cam_yaw -= event.relative.x * 0.003
		_cam_pitch = clampf(_cam_pitch - event.relative.y * 0.003, -0.75, 0.25)
	elif event.is_action_pressed("interact"):
		driver.try_toggle_car()


func get_speed_kmh() -> int:
	return int(round(absf(_speed) * 3.6))


func _physics_process(delta: float) -> void:
	if is_on_floor():
		velocity.y = -2.5
	else:
		velocity.y -= 24.0 * delta

	var throttle := 0.0
	var steer_in := 0.0

	if driver:
		var kb := Input.get_vector("move_left", "move_right", "move_forward", "move_backward")
		var touch_v: Vector2 = driver.touch_move_vec
		var combined := kb + touch_v
		if combined.length() > 1.0:
			combined = combined.normalized()
		throttle = -combined.y
		steer_in = -combined.x
		driver.global_position = global_position + Vector3(0.0, 2.2, 0.0)

		var braking := Input.is_action_pressed("jump")
		if braking:
			_speed = move_toward(_speed, 0.0, brake_decel * 1.8 * delta)
		elif throttle > 0.05:
			_speed = move_toward(_speed, max_speed * throttle, accel * delta)
		elif throttle < -0.05:
			_speed = move_toward(_speed, reverse_speed * throttle, accel * delta)
		else:
			_speed = move_toward(_speed, 0.0, 10.0 * delta)

		if absf(_speed) > 0.5:
			var dir_sign := 1.0 if _speed >= 0.0 else -1.0
			var speed_factor := clampf(absf(_speed) / 7.0, 0.40, 1.0)
			rotate_y(steer_in * turn_rate * speed_factor * dir_sign * delta)
	else:
		_speed = move_toward(_speed, 0.0, 12.0 * delta)

	var fwd := -global_transform.basis.z
	fwd.y = 0.0
	fwd = fwd.normalized()
	velocity.x = fwd.x * _speed
	velocity.z = fwd.z * _speed

	move_and_slide()

	# Vehicle ram impact against AI bots
	if driver and absf(_speed) > 4.2:
		for bot in get_tree().get_nodes_in_group("bots"):
			if bot is Node3D and not bool(bot.get("is_dead")):
				if (bot as Node3D).global_position.distance_to(global_position) < 2.55:
					if bot.has_method("take_damage"):
						bot.take_damage(75.0, driver)

	# Hard terrain floor clamp fail-safe
	var floor_h := TerrainData.get_height(global_position.x, global_position.z)
	if global_position.y < floor_h:
		global_position.y = floor_h
		if velocity.y < 0.0:
			velocity.y = 0.0

	# Align car pitch/roll smoothly with ground normal
	if is_on_floor():
		var n := get_floor_normal()
		var target_up := n.normalized()
		var cur_fwd := -global_transform.basis.z
		var right := cur_fwd.cross(target_up).normalized()
		if right.length() > 0.01:
			var new_fwd := target_up.cross(right).normalized()
			var target_basis := Basis(right, target_up, -new_fwd).orthonormalized()
			_car_root.global_transform.basis = _car_root.global_transform.basis.slerp(target_basis, delta * 8.0)

	# Spin & steer wheels preserving original GLB orientation
	_steer_angle = lerpf(_steer_angle, steer_in * 0.40, delta * 10.0)
	_wheel_spin += (_speed / 0.34) * delta
	for wf in _wheels_front:
		var rest_b: Basis = _wheel_rest.get(wf, Basis.IDENTITY)
		wf.transform.basis = Basis(Vector3.UP, _steer_angle) * Basis(Vector3.RIGHT, _wheel_spin) * rest_b
	for wr in _wheels_rear:
		var rest_b: Basis = _wheel_rest.get(wr, Basis.IDENTITY)
		wr.transform.basis = Basis(Vector3.RIGHT, _wheel_spin) * rest_b

	if driver:
		_cam_pivot.rotation = Vector3(_cam_pitch, _cam_yaw, 0.0)
		var cam_pos := _camera.global_position
		var cam_floor := TerrainData.get_height(cam_pos.x, cam_pos.z) + 0.8
		if cam_pos.y < cam_floor:
			_camera.global_position.y = cam_floor
