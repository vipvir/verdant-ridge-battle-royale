extends Node3D
## Loads terrain HeightMapShape3D collider, base map GLB, 3,000 realistic MultiMesh trees/palms/bushes, and FF/PUBG buildings.

@export var map_scene_path: String = "res://assets/verdant_ridge_full_map.glb"

var _collision_prefixes := ["Bridges", "POI_", "Environment_Boulders"]
var _loot_items: Array[Node3D] = []
var _loot_phase: float = 0.0
var _player_ref: Node3D = null


func _ready() -> void:
	TerrainData.ensure_loaded()
	_player_ref = get_parent().get_node_or_null("Player") as Node3D
	# 1. Native HeightMapShape3D collider on layer 1
	add_child(TerrainData.create_terrain_collider())

	# 2. Load visual map + bridges + landmarks
	var packed := load(map_scene_path) as PackedScene
	if packed:
		var inst := packed.instantiate()
		inst.name = "VerdantRidgeMap"
		add_child(inst)
		_setup_collisions_recursive(inst, _collision_prefixes)
	else:
		push_error("Failed to load map GLB at: " + map_scene_path)

	# 3. Spawn 3,000 realistic instanced trees, palms & bushes via MultiMeshInstance3D
	_spawn_foliage_multimeshes()

	# 4. Place normalized Free Fire & PUBG buildings flush to terrain height
	_spawn_ff_pubg_landmarks()

	# 5. Spawn interactive Battle Royale loot pickups (Medkits, Drinks, Grenades, Gloo Walls, Ammo, Weapons)
	_spawn_loot_pickups()


func _setup_collisions_recursive(node: Node, prefixes: Array) -> void:
	if node is MeshInstance3D:
		var mi := node as MeshInstance3D
		if mi.mesh != null:
			if mi.name == "Terrain":
				var detail_tex := _build_terrain_detail_tex()
				for si in range(mi.mesh.get_surface_count()):
					var smat := mi.mesh.surface_get_material(si)
					if smat is StandardMaterial3D:
						var tm := smat as StandardMaterial3D
						tm.roughness = 0.96
						tm.metallic = 0.0
						tm.metallic_specular = 0.08
						if detail_tex:
							var ov := StandardMaterial3D.new()
							ov.albedo_texture = detail_tex
							ov.albedo_color = Color(1.0, 1.0, 1.0, 0.24)
							ov.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
							ov.depth_draw_mode = BaseMaterial3D.DEPTH_DRAW_DISABLED
							ov.uv1_triplanar = true
							ov.uv1_scale = Vector3(0.32, 0.32, 0.32)
							ov.roughness = 0.94
							ov.metallic_specular = 0.05
							tm.next_pass = ov
			var nname: String = mi.name
			var pname: String = mi.get_parent().name if mi.get_parent() else ""
			var hit := prefixes.is_empty()
			if not hit:
				for prefix in prefixes:
					if nname.begins_with(prefix) or pname.begins_with(prefix):
						hit = true
						break
			if hit and mi.mesh.get_surface_count() > 0:
				var shape: Shape3D = mi.mesh.create_trimesh_shape()
				if shape != null:
					var sb := StaticBody3D.new()
					var cs := CollisionShape3D.new()
					cs.shape = shape
					sb.add_child(cs)
					mi.add_child(sb)
	for child in node.get_children():
		_setup_collisions_recursive(child, prefixes)


func _build_terrain_detail_tex() -> ImageTexture:
	var sz := 128
	var img := Image.create(sz, sz, false, Image.FORMAT_RGBA8)
	var rng := RandomNumberGenerator.new()
	rng.seed = 42077
	for y in range(sz):
		for x in range(sz):
			var n := rng.randi_range(-28, 28)
			var v := clampi(128 + n, 70, 185)
			img.set_pixel(x, y, Color8(v, clampi(v + rng.randi_range(-6, 6), 65, 190), clampi(v - 6, 60, 180), 255))
	img.generate_mipmaps()
	return ImageTexture.create_from_image(img)


func _extract_first_mesh(glb_path: String) -> Mesh:
	var packed := load(glb_path) as PackedScene
	if not packed:
		return null
	var tmp := packed.instantiate()
	var found := _find_mesh_recursive(tmp)
	tmp.queue_free()
	return found


func _find_mesh_recursive(node: Node) -> Mesh:
	if node is MeshInstance3D and node.mesh != null:
		return node.mesh
	for c in node.get_children():
		var m := _find_mesh_recursive(c)
		if m:
			return m
	return null


func _spawn_foliage_multimeshes() -> void:
	var f := FileAccess.open("res://assets/foliage_instances.bin", FileAccess.READ)
	if not f:
		return
	var total := f.get_32()
	var groups := {0: [], 1: [], 2: [], 3: [], 4: [], 5: []}
	for _i in range(total):
		var x := f.get_float()
		var y := f.get_float()
		var z := f.get_float()
		var sc := f.get_float()
		var yaw := f.get_float()
		var ftype := f.get_32()
		if ftype in groups:
			groups[ftype].append([x, y, z, sc, yaw])
	f.close()

	var mesh_paths := {
		0: "res://assets/pine_tree.glb",
		1: "res://assets/broadleaf_tree.glb",
		2: "res://assets/tropical_bush.glb",
		3: "res://assets/palm_tree.glb",
		4: "res://assets/rock_boulder.glb",
		5: "res://assets/rock_stylized.glb",
	}
	var names := {
		0: "PineTreesMultiMesh",
		1: "BroadleafTreesMultiMesh",
		2: "BushesMultiMesh",
		3: "PalmTreesMultiMesh",
		4: "RockBouldersMultiMesh",
		5: "StylizedRocksMultiMesh",
	}

	var rock_col_body := StaticBody3D.new()
	rock_col_body.name = "RockColliders"
	rock_col_body.collision_layer = 1
	add_child(rock_col_body)

	const GRID_N := 6
	const WORLD_MIN := -1024.0
	const CELL_SIZE := 2048.0 / float(GRID_N)

	for ftype in [0, 1, 2, 3, 4, 5]:
		var list: Array = groups[ftype]
		if list.is_empty():
			continue
		var mesh := _extract_first_mesh(mesh_paths[ftype])
		if not mesh:
			continue

		var buckets := {}
		for d in list:
			var px := float(d[0])
			var pz := float(d[2])
			var psc := float(d[3])
			var th := TerrainData.get_height(px, pz)
			# Clamp every rock/tree flush onto terrain (zero floating boulders on cliff edges)
			var fy := minf(float(d[1]), th) - (0.48 * psc if (ftype == 4 or ftype == 5) else 0.20)
			d[1] = fy

			var gx := clampi(int((px - WORLD_MIN) / CELL_SIZE), 0, GRID_N - 1)
			var gz := clampi(int((pz - WORLD_MIN) / CELL_SIZE), 0, GRID_N - 1)
			var key := gx * GRID_N + gz
			if not (key in buckets):
				buckets[key] = []
			(buckets[key] as Array).append(d)

			if ftype == 4 or ftype == 5:
				var cs := CollisionShape3D.new()
				var sp := SphereShape3D.new()
				sp.radius = 1.65 * psc
				cs.shape = sp
				cs.position = Vector3(px, fy + 1.15 * psc, pz)
				rock_col_body.add_child(cs)

		var vis_dist := 210.0
		if ftype == 2:
			vis_dist = 115.0
		elif ftype == 4 or ftype == 5:
			vis_dist = 240.0

		for key in buckets:
			var sub: Array = buckets[key]
			var mmi := MultiMeshInstance3D.new()
			mmi.name = "%s_C%d" % [names[ftype], int(key)]
			var mm := MultiMesh.new()
			mm.transform_format = MultiMesh.TRANSFORM_3D
			mm.mesh = mesh
			mm.instance_count = sub.size()
			for idx in range(sub.size()):
				var d: Array = sub[idx]
				var basis := Basis(Vector3.UP, float(d[4])).scaled(Vector3.ONE * float(d[3]))
				var xf := Transform3D(basis, Vector3(float(d[0]), float(d[1]), float(d[2])))
				mm.set_instance_transform(idx, xf)
			mmi.multimesh = mm
			mmi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
			mmi.visibility_range_end = vis_dist
			add_child(mmi)


func _spawn_ff_pubg_landmarks() -> void:
	var props_root := Node3D.new()
	props_root.name = "FF_PUBG_Landmarks"
	add_child(props_root)

	var cache := {}
	var placements := [
		# Free Fire Training Ground + compound houses at Training Yard (-260, 120)
		["res://assets/props/ff_training_ground.glb", -265.0, 115.0, 0.2, -0.08, true],
		["res://assets/props/pubg_house_a.glb", -206.0, 168.0, -0.4, -0.05, true],
		["res://assets/props/pubg_house_b.glb", -314.0, 170.0, 0.8, -0.05, true],
		["res://assets/props/ff_billboard.glb", -228.0, 194.0, 0.5, -0.12, true],

		# Verdant Hollow Main Town (40, 320) — spaced cleanly for full-size 26-35m PUBG houses
		["res://assets/props/pubg_house_3story.glb", 10.0, 305.0, 0.0, -0.15, true],
		["res://assets/props/pubg_house_3story.glb", 72.0, 345.0, 1.57, -0.15, true],
		["res://assets/props/pubg_house_a.glb", -36.0, 348.0, 0.25, -0.05, true],
		["res://assets/props/pubg_house_b.glb", 68.0, 294.0, -0.35, -0.05, true],
		["res://assets/props/pubg_house_c.glb", -38.0, 294.0, 1.45, -0.05, true],
		["res://assets/props/pubg_house_a.glb", 22.0, 378.0, 3.14, -0.05, true],
		["res://assets/props/pubg_house_b.glb", -16.0, 404.0, 0.1, -0.05, true],
		["res://assets/props/pubg_house_c.glb", 114.0, 330.0, -1.57, -0.05, true],
		["res://assets/props/pubg_house_3story.glb", 58.0, 402.0, 3.14, -0.15, true],
		["res://assets/props/ff_billboard.glb", 38.0, 266.0, 0.0, -0.12, true],
		["res://assets/props/ff_billboard.glb", 102.0, 274.0, -0.6, -0.12, true],

		# Highway & POI Free Fire Billboards
		["res://assets/props/ff_billboard.glb", -80.0, 52.0, -0.5, -0.12, true],
		["res://assets/props/ff_billboard.glb", 388.0, -395.0, -0.6, -0.12, true],
		["res://assets/props/ff_billboard.glb", -535.0, 590.0, 0.7, -0.12, true],

		# Summit Citadel (160, -220)
		["res://assets/props/pubg_house_3story.glb", 184.0, -195.0, 0.2, -0.15, true],
		["res://assets/props/pubg_house_b.glb", 138.0, -206.0, 0.35, -0.05, true],
		["res://assets/props/pubg_house_c.glb", 128.0, -252.0, -1.2, -0.05, true],

		# Skyline Airfield (420, -440)
		["res://assets/props/pubg_house_3story.glb", 376.0, -478.0, -0.6, -0.15, true],
		["res://assets/props/pubg_house_a.glb", 464.0, -402.0, 2.5, -0.05, true],
		["res://assets/props/pubg_house_b.glb", 392.0, -412.0, 0.9, -0.05, true],

		# Hydro Dam Banks (-350, -350, cleanly off the highway)
		["res://assets/props/pubg_house_a.glb", -382.0, -328.0, 0.78, -0.05, true],
		["res://assets/props/pubg_house_b.glb", -312.0, -378.0, -2.35, -0.05, true],

		# Port Coral (-580, 640) & Ironworks (-160, 560)
		["res://assets/props/pubg_house_3story.glb", -618.0, 658.0, 0.3, -0.15, true],
		["res://assets/props/pubg_house_c.glb", -560.0, 616.0, 0.4, -0.05, true],
		["res://assets/props/pubg_house_a.glb", -542.0, 672.0, -1.1, -0.05, true],
		["res://assets/props/pubg_house_b.glb", -196.0, 596.0, 0.5, -0.05, true],
		["res://assets/props/pubg_house_a.glb", -124.0, 536.0, -0.4, -0.05, true],

		# Terrace Farms (520, 40), Cliffside Ruins (-640, -60) & Beacon Crag (740, -560)
		["res://assets/props/pubg_house_a.glb", 498.0, 18.0, 0.25, -0.05, true],
		["res://assets/props/pubg_house_b.glb", 548.0, 62.0, -0.8, -0.05, true],
		["res://assets/props/pubg_house_c.glb", 492.0, 74.0, 1.3, -0.05, true],
		["res://assets/props/pubg_house_b.glb", -658.0, -38.0, -0.3, -0.05, true],
		["res://assets/props/pubg_house_3story.glb", 756.0, -536.0, 0.6, -0.15, true],
		["res://assets/props/pubg_house_a.glb", 714.0, -582.0, -0.9, -0.05, true],
	]

	for item in placements:
		var path: String = item[0]
		if not path in cache:
			cache[path] = load(path) as PackedScene
		var packed: PackedScene = cache[path]
		if not packed:
			continue
		var x: float = item[1]
		var z: float = item[2]
		var yaw: float = item[3]
		var sink: float = item[4]
		var with_col: bool = item[5]
		var y := TerrainData.get_height(x, z) + sink
		var inst := packed.instantiate() as Node3D
		inst.position = Vector3(x, y, z)
		inst.rotation.y = yaw
		props_root.add_child(inst)
		var is_training := path.ends_with("ff_training_ground.glb")
		var is_major := is_training or path.ends_with("3story.glb") or path.ends_with("billboard.glb")
		var vis_dist := 320.0 if is_major else 240.0
		_apply_culling_recursive(inst, vis_dist, not is_training)
		if with_col:
			_setup_collisions_recursive(inst, [])


func _apply_culling_recursive(node: Node, max_dist: float, shadows_on: bool) -> void:
	if node is GeometryInstance3D:
		var gi := node as GeometryInstance3D
		gi.visibility_range_end = max_dist
		if not shadows_on:
			gi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	for child in node.get_children():
		_apply_culling_recursive(child, max_dist, shadows_on)


func _spawn_loot_pickups() -> void:
	var loot_root := Node3D.new()
	loot_root.name = "LootPickups"
	add_child(loot_root)

	# [type, label, amount, x, z, color]
	var specs := [
		# Right around Verdant Hollow spawn (34, 282) for instant pickup testing
		["medkit",    "Medkit",        1,  28.0, 276.0, Color(0.95, 0.22, 0.22)],
		["drink",     "Energy Drink",  1,  31.0, 274.0, Color(0.20, 0.72, 1.00)],
		["m4",        "M4A1 Rifle",    1,  35.5, 278.5, Color(0.95, 0.62, 0.16)],
		["grenade",   "Frag Grenade",  2,  38.0, 277.0, Color(0.32, 0.76, 0.28)],
		["gloo_wall", "Gloo Wall",     2,  29.0, 287.0, Color(0.15, 0.88, 0.92)],
		["ammo",      ".50 / 5.56 Ammo",18, 37.0, 288.0, Color(0.96, 0.78, 0.22)],
		["katana",    "Katana",        1,  24.0, 283.0, Color(0.82, 0.88, 0.96)],
		["medkit",    "Medkit",        1,  16.0, 302.0, Color(0.95, 0.22, 0.22)],
		["drink",     "Energy Drink",  1,  64.0, 304.0, Color(0.20, 0.72, 1.00)],
		["gloo_wall", "Gloo Wall",     2,  26.0, 342.0, Color(0.15, 0.88, 0.92)],
		# Training Yard (-260, 120)
		["medkit",    "Medkit",        1, -252.0, 122.0, Color(0.95, 0.22, 0.22)],
		["m4",        "M4A1 Rifle",    1, -256.0, 118.0, Color(0.95, 0.62, 0.16)],
		["drink",     "Energy Drink",  2, -264.0, 126.0, Color(0.20, 0.72, 1.00)],
		["ammo",      ".50 / 5.56 Ammo",24, -258.0, 112.0, Color(0.96, 0.78, 0.22)],
		["grenade",   "Frag Grenade",  2, -268.0, 118.0, Color(0.32, 0.76, 0.28)],
		["gloo_wall", "Gloo Wall",     2, -248.0, 114.0, Color(0.15, 0.88, 0.92)],
		# Summit Citadel (160, -220)
		["medkit",    "Medkit",        2,  156.0, -214.0, Color(0.95, 0.22, 0.22)],
		["m4",        "M4A1 Rifle",    1,  162.0, -218.0, Color(0.95, 0.62, 0.16)],
		["gloo_wall", "Gloo Wall",     2,  166.0, -224.0, Color(0.15, 0.88, 0.92)],
		["drink",     "Energy Drink",  2,  148.0, -212.0, Color(0.20, 0.72, 1.00)],
		# Skyline Airfield (420, -440)
		["ammo",      ".50 / 5.56 Ammo",30,  418.0, -432.0, Color(0.96, 0.78, 0.22)],
		["m4",        "M4A1 Rifle",    1,  422.0, -436.0, Color(0.95, 0.62, 0.16)],
		["grenade",   "Frag Grenade",  3,  426.0, -442.0, Color(0.32, 0.76, 0.28)],
		["gloo_wall", "Gloo Wall",     3,  412.0, -446.0, Color(0.15, 0.88, 0.92)],
		["medkit",    "Medkit",        1,  428.0, -430.0, Color(0.95, 0.22, 0.22)],
		# Port Coral (-580, 640) & Ironworks (-160, 560) & Terrace Farms (520, 40)
		["medkit",    "Medkit",        1, -572.0,  630.0, Color(0.95, 0.22, 0.22)],
		["m4",        "M4A1 Rifle",    1, -576.0,  636.0, Color(0.95, 0.62, 0.16)],
		["drink",     "Energy Drink",  2, -566.0,  624.0, Color(0.20, 0.72, 1.00)],
		["gloo_wall", "Gloo Wall",     2, -156.0,  556.0, Color(0.15, 0.88, 0.92)],
		["ammo",      ".50 / 5.56 Ammo",24, -164.0,  564.0, Color(0.96, 0.78, 0.22)],
		["drink",     "Energy Drink",  2,  516.0,   36.0, Color(0.20, 0.72, 1.00)],
		["grenade",   "Frag Grenade",  2,  530.0,   48.0, Color(0.32, 0.76, 0.28)],
	]

	var med_ps := load("res://assets/props/prop_medkit.glb") as PackedScene
	var drk_ps := load("res://assets/props/prop_drink.glb") as PackedScene
	var grn_ps := load("res://assets/props/prop_grenade.glb") as PackedScene
	var m4_ps := load("res://assets/props/prop_m4_rifle.glb") as PackedScene
	var kat_ps := load("res://assets/props/katana.glb") as PackedScene
	var box_ps := load("res://assets/props/prop_lootbox.glb") as PackedScene
	var pst_ps := load("res://assets/free_fire_pistol.glb") as PackedScene

	for i in range(specs.size()):
		var s: Array = specs[i]
		var ltype: String = s[0]
		var llabel: String = s[1]
		var amt: int = s[2]
		var x: float = s[3]
		var z: float = s[4]
		var col: Color = s[5]
		var y := TerrainData.get_height(x, z) + 0.18

		var item := Node3D.new()
		item.name = "Loot_%d_%s" % [i, ltype]
		item.position = Vector3(x, y, z)
		item.add_to_group("br_loot")
		item.set_meta("loot_type", ltype)
		item.set_meta("loot_label", llabel)
		item.set_meta("loot_amount", amt)

		# Glowing ground beacon ring
		var ring_mi := MeshInstance3D.new()
		var ring_m := CylinderMesh.new()
		ring_m.top_radius = 0.55
		ring_m.bottom_radius = 0.62
		ring_m.height = 0.04
		var ring_mat := StandardMaterial3D.new()
		ring_mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
		ring_mat.albedo_color = Color(col.r, col.g, col.b, 0.52)
		ring_mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
		ring_mi.mesh = ring_m
		ring_mi.material_override = ring_mat
		ring_mi.position.y = -0.14
		item.add_child(ring_mi)

		# Real 3D Sketchfab mesh inside spin holder
		var spin_wrap := Node3D.new()
		spin_wrap.name = "SpinModel"
		item.add_child(spin_wrap)

		var loaded_inst: Node3D = null
		if ltype == "medkit" and med_ps:
			loaded_inst = med_ps.instantiate() as Node3D
			loaded_inst.scale = Vector3.ONE * 1.45
		elif ltype == "drink" and drk_ps:
			loaded_inst = drk_ps.instantiate() as Node3D
			loaded_inst.scale = Vector3.ONE * 1.35
		elif ltype == "grenade" and grn_ps:
			loaded_inst = grn_ps.instantiate() as Node3D
			loaded_inst.scale = Vector3.ONE * 1.60
		elif ltype == "m4" and m4_ps:
			loaded_inst = m4_ps.instantiate() as Node3D
			loaded_inst.scale = Vector3.ONE * 1.15
			loaded_inst.position.y = 0.22
			loaded_inst.rotation_degrees = Vector3(12.0, 0.0, 8.0)
		elif ltype == "katana" and kat_ps:
			loaded_inst = kat_ps.instantiate() as Node3D
			loaded_inst.scale = Vector3.ONE * 1.05
			loaded_inst.position.y = 0.24
			loaded_inst.rotation_degrees = Vector3(0.0, 0.0, 72.0)
		elif ltype == "ammo" and box_ps:
			loaded_inst = box_ps.instantiate() as Node3D
			loaded_inst.scale = Vector3.ONE * 0.90
			loaded_inst.position.y = -0.10
		elif ltype == "ammo" and pst_ps:
			loaded_inst = pst_ps.instantiate() as Node3D
			loaded_inst.scale = Vector3.ONE * 0.42
			loaded_inst.position.y = 0.16

		if loaded_inst:
			spin_wrap.add_child(loaded_inst)
		else:
			var body_mi := MeshInstance3D.new()
			var mat := StandardMaterial3D.new()
			mat.albedo_color = col
			mat.emission_enabled = true
			mat.emission = col * 0.55
			if ltype == "katana":
				var bm := BoxMesh.new()
				bm.size = Vector3(0.08, 0.08, 1.05)
				body_mi.mesh = bm
				body_mi.position.y = 0.14
			elif ltype == "gloo_wall":
				var bm := BoxMesh.new()
				bm.size = Vector3(0.46, 0.30, 0.16)
				body_mi.mesh = bm
				body_mi.position.y = 0.16
			else:
				var bm := BoxMesh.new()
				bm.size = Vector3(0.38, 0.22, 0.28)
				body_mi.mesh = bm
				body_mi.position.y = 0.14
			body_mi.material_override = mat
			spin_wrap.add_child(body_mi)

		loot_root.add_child(item)
		_loot_items.append(item)


func _process(delta: float) -> void:
	_loot_phase += delta
	if _loot_items.is_empty():
		return
	var ppos := _player_ref.global_position if (_player_ref and is_instance_valid(_player_ref)) else Vector3.ZERO
	var valid_list: Array[Node3D] = []
	for item in _loot_items:
		if not is_instance_valid(item):
			continue
		valid_list.append(item)
		if item.global_position.distance_squared_to(ppos) < 2025.0:
			var sw := item.get_node_or_null("SpinModel") as Node3D
			if sw:
				sw.rotation.y += delta * 1.6
				sw.position.y = 0.08 + sin(_loot_phase * 2.8 + item.position.x) * 0.06
	_loot_items = valid_list
