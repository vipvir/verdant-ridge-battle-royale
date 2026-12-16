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


static func apply_outfit_shaders(char_inst: Node3D, gs: Node) -> void:
	if not char_inst or not gs:
		return
	var meshes: Array[MeshInstance3D] = []
	_collect_meshes(char_inst, meshes)
	var st_top: Dictionary = gs.get_style_dict(gs.equipped_top)
	var st_pants: Dictionary = gs.get_style_dict(gs.equipped_pants)
	var st_shoes: Dictionary = gs.get_style_dict(gs.equipped_shoes)

	for mi in meshes:
		if not mi.mesh:
			continue
		var mname: String = mi.name.to_lower()
		for sidx in range(mi.mesh.get_surface_count()):
			var surf_mat: Material = mi.get_active_material(sidx)
			var sname: String = mi.mesh.surface_get_name(sidx).to_lower()
			var mat_name: String = surf_mat.resource_name.to_lower() if surf_mat else ""
			var key: String = mname + " " + sname + " " + mat_name
			var tex: Texture2D = _extract_base_tex(surf_mat)

			if ("outfit_top" in key or "top" in sname) and float(st_top.get("glow_str", 0.0)) > 0.01:
				mi.set_surface_override_material(sidx, make_evo_material(tex, st_top, false, 1.0))
			elif ("outfit_bottom" in key or "bottom" in key or "pants" in key) and float(st_pants.get("glow_str", 0.0)) > 0.01:
				var pstyle: Dictionary = st_pants.duplicate()
				pstyle["dark"] = Color(0.08, 0.09, 0.11)
				mi.set_surface_override_material(sidx, make_evo_material(tex, pstyle, true, 0.0))
			elif ("outfit_footwear" in key or "footwear" in key or "shoes" in key) and float(st_shoes.get("glow_str", 0.0)) > 0.01:
				mi.set_surface_override_material(sidx, make_evo_material(tex, st_shoes, false, 1.0))
			elif "hair" in key and gs.equipped_head in ["tactical_helm", "halo_helm", "spiky_hair"]:
				mi.visible = false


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


static func attach_vfx_aura(parent: Node3D, vfx_style: String) -> void:
	if not parent or vfx_style == "none" or vfx_style == "":
		return
	var parts := create_particle_vfx(vfx_style, 0.36, 1.25)
	if parts:
		parts.name = "CharVFXAura"
		parts.position = Vector3(0.0, 0.95, 0.0)
		parent.add_child(parts)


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


static func attach_headgear(skel: Skeleton3D, bone_ids: Dictionary, head_id: String, gs: Node = null) -> Node3D:
	if not skel or not ("head" in bone_ids) or head_id == "none" or head_id == "":
		return null
	if head_id == "shadow_mask":
		var attach := BoneAttachment3D.new()
		attach.name = "HeadgearAttach"
		attach.bone_name = skel.get_bone_name(bone_ids["head"])
		skel.add_child(attach)
		var holder := Node3D.new()
		attach.add_child(holder)
		holder.add_child(build_shadow_mask_mesh())
		var calibrate := func():
			if is_instance_valid(attach) and is_instance_valid(holder):
				var wsc := attach.global_transform.basis.x.length()
				if wsc > 0.0001: holder.scale = Vector3.ONE / wsc
		calibrate.call_deferred()
		return attach
	if head_id == "halo_helm":
		var attach := BoneAttachment3D.new()
		attach.name = "HeadgearAttach"
		attach.bone_name = skel.get_bone_name(bone_ids["head"])
		skel.add_child(attach)
		var holder := Node3D.new()
		attach.add_child(holder)
		var packed := load("res://assets/props/cyber_helm.glb") as PackedScene
		if packed:
			var helm := packed.instantiate() as Node3D
			helm.rotation.y = PI * 0.5
			helm.position = Vector3(0.0, -1.53, 0.01)
			helm.scale = Vector3.ONE * 0.88
			holder.add_child(helm)
		var calibrate := func():
			if is_instance_valid(attach) and is_instance_valid(holder):
				var wsc := attach.global_transform.basis.x.length()
				if wsc > 0.0001: holder.scale = Vector3.ONE / wsc
		calibrate.call_deferred()
		return attach
	if gs and (head_id in gs.HEAD_ITEMS):
		var glb_p: String = gs.HEAD_ITEMS[head_id].get("glb", "")
		return _attach_calibrated_bone_glb(skel, bone_ids, "head", "HeadgearAttach", glb_p)
	return null


static func attach_backgear(skel: Skeleton3D, bone_ids: Dictionary, back_id: String, gs: Node) -> Node3D:
	if not skel or not gs or not (back_id in gs.BACK_ITEMS) or back_id == "none":
		return null
	var glb_p: String = gs.BACK_ITEMS[back_id].get("glb", "")
	var style: Dictionary = gs.get_style_dict(gs.equipped_top) if back_id == "cyber_wings" else {}
	return _attach_calibrated_bone_glb(skel, bone_ids, "spine2", "BackgearAttach", glb_p, style)


static func attach_jacket_3d(skel: Skeleton3D, bone_ids: Dictionary, jacket_id: String, gs: Node) -> Node3D:
	if not skel or not gs or not (jacket_id in gs.JACKET_ITEMS) or jacket_id == "none":
		return null
	var glb_p: String = gs.JACKET_ITEMS[jacket_id].get("glb", "")
	var style: Dictionary = gs.get_style_dict(gs.equipped_top)
	return _attach_calibrated_bone_glb(skel, bone_ids, "spine2", "Jacket3DAttach", glb_p, style)


static func tint_weapon_node(node: Node3D, accent: Color, glow: Color, strength: float = 1.20) -> void:
	if strength <= 0.01:
		return
	var meshes: Array[MeshInstance3D] = []
	_collect_meshes(node, meshes)
	for mi in meshes:
		if not mi.mesh:
			continue
		for sidx in range(mi.mesh.get_surface_count()):
			var tex := _extract_base_tex(mi.get_active_material(sidx))
			var sm := make_evo_material(tex, {
				"dark": Color(0.11, 0.11, 0.14),
				"accent": accent,
				"bright": accent.lightened(0.25),
				"glow": glow,
				"glow_str": strength,
			}, false, 0.0)
			mi.set_surface_override_material(sidx, sm)


static func build_equipped_weapon_visual(gun_id: String, gs: Node) -> Node3D:
	## ONE SINGLE CANONICAL WEAPON SOCKET: ALL 12 weapons mount at Basis.IDENTITY!
	var spec: Dictionary = gs.WEAPONS.get(gun_id, gs.WEAPONS["akm"])
	var skin: Dictionary = gs.WEAPON_SKINS.get(gs.equipped_gun_skin, gs.WEAPON_SKINS["dragon_flame"])
	var root := Node3D.new()
	root.name = "EquippedWeaponVisual"
	var packed := load(spec["glb"]) as PackedScene
	if not packed:
		return root
	var inst := packed.instantiate() as Node3D
	inst.transform = Transform3D(Basis.IDENTITY, Vector3(0.0, 0.04, 0.0))
	if float(skin.get("str", 0.0)) > 0.01:
		tint_weapon_node(inst, skin["accent"], skin["glow"], float(skin["str"]))
		var vfx_p := create_particle_vfx(skin["vfx"], 0.06, 0.35)
		if vfx_p:
			vfx_p.position = Vector3(0.0, 0.35, 0.0)
			root.add_child(vfx_p)
	root.add_child(inst)
	return root
