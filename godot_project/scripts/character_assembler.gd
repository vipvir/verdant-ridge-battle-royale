class_name CharacterAssembler
extends RefCounted
## Shared Master Rig Character + Modular Sketchfab Gear + Canonical RightHand Weapon + Animated VFX Builder.

const EVO_SHADER := preload("res://assets/shaders/evo_outfit.gdshader")


static func find_skeleton(node: Node) -> Skeleton3D:
	if node is Skeleton3D:
		return node
	for c in node.get_children():
		var r := find_skeleton(c)
		if r:
			return r
	return null


static func find_anim_player(node: Node) -> AnimationPlayer:
	if node is AnimationPlayer:
		return node
	for c in node.get_children():
		var r := find_anim_player(c)
		if r:
			return r
	return null


static func clean_bone_token(bname: String) -> String:
	var s := bname.to_lower()
	if s.begins_with("mixamorig:"):
		s = s.substr(10)
	elif s.begins_with("mixamorig_"):
		s = s.substr(10)
	return s.split("_")[0]


static func cache_bones(skel: Skeleton3D) -> Dictionary:
	var ids := {}
	if not skel:
		return ids
	for i in range(skel.get_bone_count()):
		var tok := clean_bone_token(skel.get_bone_name(i))
		if not (tok in ids):
			ids[tok] = i
	return ids


static func compute_character_height(char_inst: Node3D) -> float:
	var skel := find_skeleton(char_inst)
	if not skel:
		return 1.80
	var ids := cache_bones(skel)
	var top_i := -1
	for k in ["headtop_end", "head", "neck"]:
		if k in ids:
			top_i = ids[k]
			break
	if top_i < 0:
		return 1.80
	var p := skel.global_transform * skel.get_bone_global_pose(top_i).origin
	var h := p.y - char_inst.global_position.y
	if "headtop_end" in ids:
		return maxf(0.1, h)
	# V6 52-bone heroes stop at Head (~0.22m below crown)
	return maxf(0.1, h + 0.22)


static func normalize_character_scale(char_inst: Node3D, target_height: float = 1.80) -> void:
	var cur_h := compute_character_height(char_inst)
	if cur_h > 0.05:
		var factor := target_height / cur_h
		char_inst.scale *= factor


static func _collect_meshes(node: Node, out: Array[MeshInstance3D]) -> void:
	if node is MeshInstance3D:
		out.append(node)
	for c in node.get_children():
		_collect_meshes(c, out)


static func _extract_base_tex(mat: Material) -> Texture2D:
	if mat is StandardMaterial3D:
		return mat.albedo_texture
	if mat is ShaderMaterial:
		return mat.get_shader_parameter("albedo_tex") as Texture2D
	return null


static func make_evo_material(base_tex: Texture2D, style_dict: Dictionary, is_pants: bool = false, preserve_white: float = 1.0) -> ShaderMaterial:
	var sm := ShaderMaterial.new()
	sm.shader = EVO_SHADER
	if base_tex:
		sm.set_shader_parameter("albedo_tex", base_tex)
	sm.set_shader_parameter("use_remap", true)
	sm.set_shader_parameter("base_dark", style_dict.get("dark", Color(0.10, 0.11, 0.14)))
	sm.set_shader_parameter("accent_col", style_dict.get("accent", Color(0.92, 0.10, 0.16)))
	sm.set_shader_parameter("bright_col", style_dict.get("bright", Color(0.94, 0.95, 0.97)))
	sm.set_shader_parameter("glow_col", style_dict.get("glow", Color(1.0, 0.18, 0.22)))
	sm.set_shader_parameter("glow_strength", float(style_dict.get("glow_str", 0.8)) * (0.45 if is_pants else 1.0))
	sm.set_shader_parameter("evo_speed", 1.5)
	sm.set_shader_parameter("preserve_white", preserve_white)
	return sm


static func apply_outfit_shaders(_char_inst: Node3D, _gs: Node) -> void:
	# All character outfits deleted: pure unclothed base character only.
	return


static func create_particle_vfx(vfx_style: String, radius: float = 0.25, span_y: float = 0.55) -> CPUParticles3D:
	if vfx_style == "none" or vfx_style == "":
		return null
	var p := CPUParticles3D.new()
	p.amount = 18
	p.lifetime = 0.85
	p.preprocess = 0.3
	p.emission_shape = CPUParticles3D.EMISSION_SHAPE_BOX
	p.emission_box_extents = Vector3(radius, span_y * 0.5, radius)
	p.direction = Vector3(0.0, 1.0, 0.0) if vfx_style == "flame" else Vector3(0.0, 0.4, 0.0)
	p.spread = 38.0 if vfx_style == "flame" else 180.0
	p.gravity = Vector3(0.0, 0.55, 0.0) if vfx_style == "flame" else Vector3(0.0, 0.15, 0.0)
	p.initial_velocity_min = 0.25
	p.initial_velocity_max = 0.75
	p.scale_amount_min = 0.035
	p.scale_amount_max = 0.075

	var mesh := BoxMesh.new()
	mesh.size = Vector3(0.04, 0.08, 0.04) if vfx_style == "flame" else Vector3(0.05, 0.05, 0.05)
	var mat := StandardMaterial3D.new()
	mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	if vfx_style == "flame":
		mat.albedo_color = Color(1.0, 0.42, 0.10)
	elif vfx_style == "lightning":
		mat.albedo_color = Color(0.22, 0.92, 1.0)
	else:
		mat.albedo_color = Color(1.0, 0.84, 0.25)
	mesh.material = mat
	p.mesh = mesh
	return p


static func attach_vfx_aura(_parent: Node3D, _vfx_style: String) -> void:
	return


static func build_shadow_mask_mesh() -> MeshInstance3D:
	var st := SurfaceTool.new()
	st.begin(Mesh.PRIMITIVE_TRIANGLES)
	var rings_y := [-0.024, -0.004, 0.016, 0.036, 0.052]
	var rings_r := [0.068,  0.082,  0.088, 0.082, 0.068]
	var rings_z := [0.084,  0.106,  0.116, 0.110, 0.092]
	var n_ang := 17
	var verts: Array[Vector3] = []
	var uvs: Array[Vector2] = []
	for ri in range(rings_y.size()):
		var yy: float = rings_y[ri]
		var rx: float = rings_r[ri]
		var rz: float = rings_z[ri]
		var v := float(ri) / float(rings_y.size() - 1)
		for ai in range(n_ang):
			var u := float(ai) / float(n_ang - 1)
			var ang := deg_to_rad(-76.0 + u * 152.0)
			var nose := (0.012 if ri >= 3 else 0.004) * exp(-pow(u - 0.5, 2.0) / 0.025)
			verts.append(Vector3(sin(ang) * rx, yy, cos(ang) * rz + nose))
			uvs.append(Vector2(u, v))
	for ri in range(rings_y.size() - 1):
		for ai in range(n_ang - 1):
			var a := ri * n_ang + ai
			var b := a + 1
			var c := a + n_ang
			var d := c + 1
			for idx in [a, c, b, b, c, d]:
				st.set_uv(uvs[idx])
				st.add_vertex(verts[idx])
	st.generate_normals()
	var mi := MeshInstance3D.new()
	mi.name = "ShadowMask"
	mi.mesh = st.commit()
	var img := Image.create(64, 32, false, Image.FORMAT_RGBA8)
	for y in range(32):
		var v := float(y) / 31.0
		for x in range(64):
			var u := float(x) / 63.0
			var tooth := (v > 0.28 and v < 0.65) and (absf(fmod(u * 6.0, 1.0) - 0.5) < 0.22)
			var col := Color(0.88, 0.12, 0.16) if tooth else Color(0.08, 0.09, 0.11)
			img.set_pixel(x, y, col)
	var tex := ImageTexture.create_from_image(img)
	var mat := StandardMaterial3D.new()
	mat.albedo_texture = tex
	mat.roughness = 0.45
	mat.metallic = 0.25
	mat.cull_mode = BaseMaterial3D.CULL_DISABLED
	mi.material_override = mat
	return mi


static func _attach_calibrated_bone_glb(skel: Skeleton3D, bone_ids: Dictionary, bone_tok: String, node_name: String, glb_path: String, shader_style: Dictionary = {}) -> BoneAttachment3D:
	if not skel or not (bone_tok in bone_ids) or glb_path == "":
		return null
	var packed := load(glb_path) as PackedScene
	if not packed:
		return null
	var attach := BoneAttachment3D.new()
	attach.name = node_name
	attach.bone_name = skel.get_bone_name(bone_ids[bone_tok])
	skel.add_child(attach)
	var holder := Node3D.new()
	attach.add_child(holder)
	var inst := packed.instantiate() as Node3D
	if not shader_style.is_empty() and float(shader_style.get("glow_str", 0.0)) > 0.01:
		tint_weapon_node(inst, shader_style.get("accent", Color.CYAN), shader_style.get("glow", Color.CYAN), float(shader_style.get("glow_str", 1.0)))
	holder.add_child(inst)
	var calibrate := func():
		if is_instance_valid(attach) and is_instance_valid(holder):
			var wsc := attach.global_transform.basis.x.length()
			if wsc > 0.0001:
				holder.scale = Vector3.ONE / wsc
	calibrate.call_deferred()
	return attach


static func attach_headgear(_skel: Skeleton3D, _bone_ids: Dictionary, _head_id: String, _gs: Node = null) -> Node3D:
	return null


static func attach_backgear(_skel: Skeleton3D, _bone_ids: Dictionary, _back_id: String, _gs: Node) -> Node3D:
	return null


static func attach_jacket_3d(_skel: Skeleton3D, _bone_ids: Dictionary, _jacket_id: String, _gs: Node) -> Node3D:
	return null


static func enhance_weapon_pbr(node: Node3D) -> void:
	## Preserve genuine 3D PBR textures/normals and upgrade flat matte dark surfaces to brushed gunmetal & satin wood.
	var meshes: Array[MeshInstance3D] = []
	_collect_meshes(node, meshes)
	for mi in meshes:
		if not mi.mesh:
			continue
		for sidx in range(mi.mesh.get_surface_count()):
			var base_mat := mi.get_active_material(sidx)
			if not (base_mat is StandardMaterial3D):
				continue
			var src := base_mat as StandardMaterial3D
			var mat := src.duplicate() as StandardMaterial3D
			if not mat.albedo_texture:
				var c := mat.albedo_color
				var lum := c.get_luminance()
				var is_wood_or_tan := (c.r > c.g * 1.12 and c.r > c.b * 1.25 and lum > 0.04)
				if is_wood_or_tan:
					mat.albedo_color = c.lightened(0.16)
					mat.metallic = 0.06
					mat.roughness = minf(mat.roughness, 0.46)
				elif lum < 0.16:
					mat.albedo_color = c.lerp(Color(0.24, 0.26, 0.30), 0.38)
					mat.metallic = maxf(mat.metallic, 0.72)
					mat.roughness = minf(mat.roughness, 0.34)
					mat.metallic_specular = 0.85
				else:
					mat.metallic = maxf(mat.metallic, 0.45)
					mat.roughness = minf(mat.roughness, 0.42)
			else:
				mat.metallic_specular = maxf(mat.metallic_specular, 0.70)
				if not mat.roughness_texture and mat.roughness > 0.75:
					mat.roughness = 0.45
			mi.set_surface_override_material(sidx, mat)


static func tint_weapon_node(node: Node3D, accent: Color, glow: Color, strength: float = 1.20) -> void:
	enhance_weapon_pbr(node)
	if strength <= 0.01:
		return
	var meshes: Array[MeshInstance3D] = []
	_collect_meshes(node, meshes)
	for mi in meshes:
		if not mi.mesh:
			continue
		for sidx in range(mi.mesh.get_surface_count()):
			var active := mi.get_active_material(sidx)
			if not (active is StandardMaterial3D):
				continue
			var mat := active.duplicate() as StandardMaterial3D
			var lum := mat.albedo_color.get_luminance()
			# Keep 3D textures/normals/specular depth intact while applying anodized metallic accent + edge glow
			if lum < 0.45 or mat.albedo_texture != null:
				mat.albedo_color = mat.albedo_color.lerp(accent, clampf(0.28 * strength, 0.12, 0.42))
			mat.metallic = maxf(mat.metallic, 0.70)
			mat.roughness = minf(mat.roughness, 0.32)
			mat.emission_enabled = true
			mat.emission = glow
			mat.emission_energy_multiplier = 0.18 * strength
			mi.set_surface_override_material(sidx, mat)


const WEAPON_GRIP_SPECS := {
	"rifle":   {"rot": Vector3(0.0, 0.0, -3.0),     "pivot": Vector3.ZERO,                    "offset": Vector3(0.002, 0.098, 0.026),  "sc": 1.00},
	"pistol":  {"rot": Vector3(0.0, 0.0, 0.0),      "pivot": Vector3.ZERO,                    "offset": Vector3(0.002, 0.095, 0.026),  "sc": 1.00},
	"katana":  {"rot": Vector3(0.0, 180.0, -68.0),  "pivot": Vector3(0.0, -0.052, 0.0),       "offset": Vector3(-0.004, 0.072, 0.024), "sc": 1.0},
	"pan":     {"rot": Vector3(0.0, 55.6, 0.0),     "pivot": Vector3(-0.015, -0.015, -0.140), "offset": Vector3(-0.004, 0.072, 0.024), "sc": 0.86},
	"medkit":  {"rot": Vector3(-90.0, 0.0, 0.0),    "pivot": Vector3(-0.055, 0.128, 0.0),     "offset": Vector3(-0.004, 0.072, 0.024), "sc": 0.78},
	"grenade": {"rot": Vector3(0.0, 0.0, 0.0),      "pivot": Vector3.ZERO,                    "offset": Vector3(-0.004, 0.074, 0.040), "sc": 0.68},
	"drink":   {"rot": Vector3(0.0, 0.0, 0.0),      "pivot": Vector3(-0.018, 0.0, 0.0),       "offset": Vector3(-0.004, 0.074, 0.042), "sc": 0.92},
}


static func get_grip_transform(grip_key: String) -> Transform3D:
	var sp: Dictionary = WEAPON_GRIP_SPECS.get(grip_key, WEAPON_GRIP_SPECS["rifle"])
	var r: Vector3 = sp["rot"]
	var b := Basis(Vector3.RIGHT, deg_to_rad(r.x)) * Basis(Vector3.BACK, deg_to_rad(r.z)) * Basis(Vector3.UP, deg_to_rad(r.y))
	var sc: float = float(sp["sc"])
	var piv: Vector3 = sp["pivot"]
	var off: Vector3 = sp["offset"]
	return Transform3D(b.scaled(Vector3.ONE * sc), off - b * (piv * sc))


static func setup_left_hand_ik(skel: Skeleton3D, bone_ids: Dictionary) -> SkeletonIK3D:
	## Runtime Free Fire/PUBG style Two-Bone Left-Hand IK pinning LeftHand onto weapon's LeftHandIK socket.
	if not skel or not ("leftarm" in bone_ids) or not ("lefthand" in bone_ids):
		return null
	var ik := SkeletonIK3D.new()
	ik.name = "LeftHandIKSolver"
	ik.root_bone = skel.get_bone_name(bone_ids["leftarm"])
	ik.tip_bone = skel.get_bone_name(bone_ids["lefthand"])
	ik.use_magnet = true
	ik.magnet = Vector3(0.42, -0.82, -0.25)
	ik.override_tip_basis = true
	ik.interpolation = 0.0
	skel.add_child(ik)
	ik.start()
	return ik


static func update_left_hand_ik(ik: SkeletonIK3D, skel: Skeleton3D, weapon_visual: Node3D, pose_style: String, target_weight: float, delta: float) -> void:
	if not is_instance_valid(ik) or not is_instance_valid(skel):
		return
	var w := clampf(target_weight, 0.0, 1.0)
	var sock: Node3D = null
	if is_instance_valid(weapon_visual) and weapon_visual.visible:
		sock = weapon_visual.find_child("LeftHandIK", true, false) as Node3D
	if not sock or pose_style in ["katana", "pan", "none", ""]:
		ik.interpolation = lerpf(ik.interpolation, 0.0, minf(1.0, delta * 14.0))
		return

	# Weapon canonical basis in world space (+Y=muzzle, +X=up, +Z=char_left)
	var wb: Basis = weapon_visual.global_transform.basis
	if weapon_visual.get_child_count() > 0 and weapon_visual.get_child(0) is Node3D:
		wb = (weapon_visual.get_child(0) as Node3D).global_transform.basis
	var gun_up := wb.x.normalized()
	var gun_fwd := wb.y.normalized()
	var gun_side := wb.z.normalized()

	var lh_palm: Vector3
	var thumb_w: Vector3
	var palm_center: Vector3
	var palm_dist := 0.094
	var palm_in := 0.018
	if pose_style == "vertical_foregrip":
		lh_palm = (-gun_side * 0.94 + gun_up * 0.30).normalized()
		thumb_w = gun_up
		palm_center = sock.global_position
		palm_dist = 0.096
		palm_in = 0.026
	elif pose_style == "pistol_cup":
		lh_palm = (gun_up * 0.70 - gun_side * 0.68).normalized()
		thumb_w = gun_fwd
		palm_center = sock.global_position - gun_up * 0.006
		palm_dist = 0.092
		palm_in = 0.022
	else:
		lh_palm = (gun_up * 0.95 - gun_side * 0.30).normalized()
		thumb_w = gun_fwd
		palm_center = sock.global_position + gun_up * 0.002

	var az := lh_palm.normalized()
	var ax := (-thumb_w).normalized()
	var lh_fwd := az.cross(ax).normalized()
	var lh_up := lh_fwd.cross(az).normalized()
	var H_wrist := palm_center - lh_fwd * palm_dist - lh_palm * palm_in

	var world_xf := Transform3D(Basis(lh_up, lh_fwd, az).orthonormalized(), H_wrist)
	ik.target = skel.global_transform.affine_inverse() * world_xf
	ik.interpolation = lerpf(ik.interpolation, w, minf(1.0, delta * 18.0))


static func build_equipped_weapon_visual(gun_id: String, gs: Node) -> Node3D:
	## Dual-Socket Weapon Builder calibrated per weapon palm grip + LeftHandIK + Muzzle!
	var spec: Dictionary = gs.WEAPONS.get(gun_id, gs.WEAPONS["akm"])
	var skin: Dictionary = gs.WEAPON_SKINS.get(gs.equipped_gun_skin, gs.WEAPON_SKINS["classic"])
	var root := Node3D.new()
	root.name = "EquippedWeaponVisual"
	root.set_meta("pose", str(spec.get("pose", "rifle_cradle")))
	root.set_meta("gun_id", gun_id)
	var packed := load(spec["glb"]) as PackedScene
	if not packed:
		return root
	var inst := packed.instantiate() as Node3D
	var grip_k := str(spec.get("anim", "rifle"))
	inst.transform = get_grip_transform(grip_k)
	if float(skin.get("str", 0.0)) > 0.01:
		tint_weapon_node(inst, skin["accent"], skin["glow"], float(skin["str"]))
		var vfx_p := create_particle_vfx(skin["vfx"], 0.06, 0.35)
		if vfx_p:
			vfx_p.position = Vector3(0.0, 0.35, 0.0)
			root.add_child(vfx_p)
	else:
		enhance_weapon_pbr(inst)
	root.add_child(inst)
	return root
