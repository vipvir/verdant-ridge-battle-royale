extends Control
## DHAKA LAST SURVIVOR — Interactive 3D Lobby & Fashion Vault (1280x720 responsive)
## Switches cleanly between Lobby (Play/Start, Character + Cyber Wolf Pet, Dhaka Hangar)
## and Vault (Fashion 3x3 grid with 9 real 3D jacket previews, 2+2 Characters, Guns, Headgear, Live Anims).

var _mode: String = "lobby"      # "lobby" or "vault"
var _vault_tab: String = "top"   # "top", "head", "pants", "shoes", "guns", "chars", "anim"

var _bg_rect: TextureRect
var _tex_lobby_bg: Texture2D
var _tex_vault_bg: Texture2D

var _vp_container: SubViewportContainer
var _viewport: SubViewport
var _stage_root: Node3D
var _hero_pivot: Node3D
var _hero_model: Node3D
var _pet_node: Node3D
var _cam_3d: Camera3D
var _anim_player: AnimationPlayer = null
var _weapon_socket: Node3D = null
var _vehicle_node: Node3D = null
var _pedestal_ring: MeshInstance3D

var _lobby_layer: Control
var _vault_layer: Control
var _gold_lbl: Label
var _diam_lbl: Label
var _bundle_title_lbl: Label
var _bundle_desc_lbl: Label
var _bundle_bar: ColorRect
var _toast_lbl: Label
var _toast_timer: float = 0.0

var _grid_container: GridContainer
var _slot_btns: Dictionary = {}
var _left_cat_btns: Dictionary = {}

var _dragging: bool = false
var _hero_yaw: float = 0.14
var _hero_anim_override: String = ""
var _gs_cache: Node = null


func _gs() -> Node:
	if _gs_cache and is_instance_valid(_gs_cache):
		return _gs_cache
	_gs_cache = get_node_or_null("/root/GameState")
	if not _gs_cache:
		_gs_cache = load("res://scripts/game_state.gd").new()
		_gs_cache.name = "GameState"
		add_child(_gs_cache)
	return _gs_cache


func _ready() -> void:
	_tex_lobby_bg = load("res://assets/ui/lobby_hangar_bg.jpg") as Texture2D
	_tex_vault_bg = load("res://assets/ui/vault_hangar_bg.jpg") as Texture2D
	_build_backdrop_and_3d_stage()
	_build_top_bar()
	_build_lobby_ui()
	_build_vault_ui()
	_rebuild_3d_hero_and_pet()
	_set_mode("lobby")


func _process(delta: float) -> void:
	if _toast_timer > 0.0:
		_toast_timer -= delta
		if _toast_timer <= 0.0 and is_instance_valid(_toast_lbl):
			_toast_lbl.visible = false
	if is_instance_valid(_hero_pivot):
		if _vault_tab == "vehicles" and _mode == "vault" and not _dragging:
			_hero_yaw += delta * 0.45
		_hero_pivot.rotation.y = lerp_angle(_hero_pivot.rotation.y, _hero_yaw, minf(1.0, delta * 12.0))


func _gui_input(event: InputEvent) -> void:
	if event is InputEventMouseButton and event.button_index == MOUSE_BUTTON_LEFT:
		_dragging = event.pressed
	elif event is InputEventMouseMotion and _dragging:
		_hero_yaw += event.relative.x * 0.011
	elif event is InputEventScreenTouch:
		_dragging = event.pressed
	elif event is InputEventScreenDrag and _dragging:
		_hero_yaw += event.relative.x * 0.011


func _style_box(bg: Color, border: Color, bw: int = 1, radius: int = 6) -> StyleBoxFlat:
	var sb := StyleBoxFlat.new()
	sb.bg_color = bg
	sb.border_color = border
	sb.set_border_width_all(bw)
	sb.set_corner_radius_all(radius)
	return sb


func _make_btn(text: String, min_sz: Vector2, bg: Color, border: Color, cb: Callable, font_sz: int = 14, col: Color = Color.WHITE, bw: int = 1) -> Button:
	var b := Button.new()
	b.text = text
	b.focus_mode = Control.FOCUS_NONE
	b.custom_minimum_size = min_sz
	b.add_theme_font_size_override("font_size", font_sz)
	b.add_theme_color_override("font_color", col)
	b.add_theme_color_override("font_hover_color", col.lightened(0.1))
	b.add_theme_color_override("font_pressed_color", Color.WHITE)
	b.add_theme_stylebox_override("normal", _style_box(bg, border, bw, 6))
	b.add_theme_stylebox_override("hover", _style_box(bg.lightened(0.12), border.lightened(0.15), bw, 6))
	b.add_theme_stylebox_override("pressed", _style_box(bg.darkened(0.15), Color.WHITE, bw, 6))
	b.pressed.connect(cb)
	return b


func _show_toast(msg: String) -> void:
	if is_instance_valid(_toast_lbl):
		_toast_lbl.text = msg
		_toast_lbl.visible = true
		_toast_timer = 2.4


func _build_backdrop_and_3d_stage() -> void:
	_bg_rect = TextureRect.new()
	_bg_rect.set_anchors_preset(Control.PRESET_FULL_RECT)
	_bg_rect.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	_bg_rect.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_COVERED
	_bg_rect.texture = _tex_lobby_bg
	_bg_rect.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(_bg_rect)

	var vig := ColorRect.new()
	vig.set_anchors_preset(Control.PRESET_FULL_RECT)
	vig.color = Color(0.02, 0.03, 0.06, 0.22)
	vig.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(vig)

	_vp_container = SubViewportContainer.new()
	_vp_container.set_anchors_preset(Control.PRESET_FULL_RECT)
	_vp_container.stretch = true
	_vp_container.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(_vp_container)

	_viewport = SubViewport.new()
	_viewport.transparent_bg = true
	_viewport.own_world_3d = true
	_viewport.msaa_3d = Viewport.MSAA_DISABLED
	_viewport.size = Vector2i(1280, 720)
	_vp_container.add_child(_viewport)

	var env := WorldEnvironment.new()
	var e := Environment.new()
	var sky := Sky.new()
	var sky_mat := ProceduralSkyMaterial.new()
	sky_mat.sky_top_color = Color(0.24, 0.34, 0.52)
	sky_mat.sky_horizon_color = Color(0.55, 0.62, 0.74)
	sky_mat.ground_bottom_color = Color(0.14, 0.16, 0.22)
	sky_mat.ground_horizon_color = Color(0.32, 0.36, 0.44)
	sky.sky_material = sky_mat
	e.sky = sky
	e.ambient_light_source = Environment.AMBIENT_SOURCE_SKY
	e.ambient_light_sky_contribution = 0.85
	e.ambient_light_energy = 0.72
	e.reflected_light_source = Environment.REFLECTION_SOURCE_SKY
	e.tonemap_mode = Environment.TONE_MAPPER_ACES
	env.environment = e
	_viewport.add_child(env)

	var key := DirectionalLight3D.new()
	key.rotation_degrees = Vector3(-34, -28, 0)
	key.light_color = Color(1.0, 0.96, 0.90)
	key.light_energy = 1.05
	key.shadow_enabled = true
	_viewport.add_child(key)

	var rim := DirectionalLight3D.new()
	rim.rotation_degrees = Vector3(-18, 148, 0)
	rim.light_color = Color(0.45, 0.78, 1.0)
	rim.light_energy = 0.68
	_viewport.add_child(rim)

	_stage_root = Node3D.new()
	_viewport.add_child(_stage_root)

	_cam_3d = Camera3D.new()
	_cam_3d.fov = 34.0
	_cam_3d.position = Vector3(0.0, 1.05, 3.65)
	_cam_3d.look_at_from_position(_cam_3d.position, Vector3(0.0, 0.90, 0.0))
	_cam_3d.current = true
	_stage_root.add_child(_cam_3d)

	_hero_pivot = Node3D.new()
	_stage_root.add_child(_hero_pivot)

	# Glowing Floor Turntable Shadow + Neon Ring
	var ring := MeshInstance3D.new()
	var torus := TorusMesh.new()
	torus.inner_radius = 0.60
	torus.outer_radius = 0.66
	var rmat := StandardMaterial3D.new()
	rmat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	rmat.albedo_color = Color(0.68, 0.35, 1.0, 0.72)
	rmat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	ring.mesh = torus
	ring.material_override = rmat
	ring.position.y = 0.01
	_pedestal_ring = ring
	_hero_pivot.add_child(ring)


func _rebuild_3d_hero_and_pet() -> void:
	if is_instance_valid(_hero_model):
		_hero_model.queue_free()
		_hero_model = null
	if is_instance_valid(_pet_node):
		_pet_node.queue_free()
		_pet_node = null
	if is_instance_valid(_vehicle_node):
		_vehicle_node.queue_free()
		_vehicle_node = null

	var cspec: Dictionary = _gs().CHARACTERS.get(_gs().selected_character, _gs().CHARACTERS["male1"])
	var packed := load(cspec["glb"]) as PackedScene
	if packed:
		_hero_model = packed.instantiate() as Node3D
		_hero_pivot.add_child(_hero_model)
		var target_h := 1.90 if str(cspec.get("gender", "M")) == "F" else 1.98
		CharacterAssembler.normalize_character_scale(_hero_model, target_h)
		CharacterAssembler.apply_outfit_shaders(_hero_model, _gs())

		var skel := CharacterAssembler.find_skeleton(_hero_model)
		var bids := CharacterAssembler.cache_bones(skel)
		CharacterAssembler.attach_headgear(skel, bids, _gs().equipped_head, _gs())
		CharacterAssembler.attach_backgear(skel, bids, _gs().equipped_back, _gs())
		CharacterAssembler.attach_jacket_3d(skel, bids, _gs().equipped_jacket_3d, _gs())
		var st_top: Dictionary = _gs().get_style_dict(_gs().equipped_top)
		CharacterAssembler.attach_vfx_aura(_hero_model, str(st_top.get("vfx", "none")))

		# Attach Equipped Weapon cleanly at Canonical Basis.IDENTITY in RightHand
		if skel and ("righthand" in bids):
			var attach := BoneAttachment3D.new()
			attach.bone_name = skel.get_bone_name(bids["righthand"])
			skel.add_child(attach)
			_weapon_socket = Node3D.new()
			attach.add_child(_weapon_socket)
			var w_vis := CharacterAssembler.build_equipped_weapon_visual(_gs().equipped_gun, _gs())
			_weapon_socket.add_child(w_vis)
			call_deferred("_calibrate_lobby_weapon_socket", attach, _weapon_socket)

		_anim_player = CharacterAssembler.find_anim_player(_hero_model)
		if _anim_player:
			for aname in _anim_player.get_animation_list():
				var a := _anim_player.get_animation(aname)
				if a:
					a.loop_mode = Animation.LOOP_LINEAR
			_play_appropriate_anim()

	# Build 3D Vehicle preview on turntable for Vehicles Vault tab
	var vspec: Dictionary = _gs().VEHICLES.get(_gs().equipped_vehicle, _gs().VEHICLES["skyline_gtr"])
	var vpacked := load(vspec["glb"]) as PackedScene
	if vpacked:
		_vehicle_node = vpacked.instantiate() as Node3D
		var vsc := 0.52 if _gs().equipped_vehicle != "moto_bike" else 0.72
		_vehicle_node.scale = Vector3.ONE * vsc
		_vehicle_node.position = Vector3(0.0, 0.04, 0.0)
		var vskin: Dictionary = _gs().VEHICLE_SKINS.get(_gs().equipped_vehicle_skin, _gs().VEHICLE_SKINS["classic"])
		if float(vskin.get("str", 0.0)) > 0.01:
			CharacterAssembler.tint_weapon_node(_vehicle_node, vskin["accent"], vskin["glow"], float(vskin["str"]))
		_hero_pivot.add_child(_vehicle_node)
		_vehicle_node.visible = (_mode == "vault" and _vault_tab == "vehicles")

	if is_instance_valid(_hero_model):
		_hero_model.visible = not (_mode == "vault" and _vault_tab == "vehicles")

	# Cyber Wolf Pet in Lobby
	if _gs().equipped_pet == "cyber_wolf":
		var p_packed := load("res://assets/pets/cyber_wolf.glb") as PackedScene
		if p_packed:
			_pet_node = p_packed.instantiate() as Node3D
			_pet_node.scale = Vector3.ONE * 0.42
			_pet_node.position = Vector3(0.76, 0.28, -0.05)
			_pet_node.rotation.y = PI * 0.5 - 0.35
			_stage_root.add_child(_pet_node)
			CharacterAssembler.tint_weapon_node(_pet_node, Color(0.14, 0.86, 1.0), Color(0.18, 0.90, 1.0))
			var pa := CharacterAssembler.find_anim_player(_pet_node)
			if pa and pa.has_animation("04_Idle"):
				var anim := pa.get_animation("04_Idle")
				if anim:
					anim.loop_mode = Animation.LOOP_LINEAR
				pa.play("04_Idle")
			_pet_node.visible = (_mode == "lobby")


func _calibrate_lobby_weapon_socket(attach: BoneAttachment3D, sock: Node3D) -> void:
	if is_instance_valid(attach) and is_instance_valid(sock):
		var sc := attach.global_transform.basis.x.length()
		if sc > 0.0001:
			sock.scale = Vector3.ONE / sc


func _play_appropriate_anim() -> void:
	if not _anim_player:
		return
	var target_anim := _hero_anim_override
	var gspec: Dictionary = _gs().WEAPONS.get(_gs().equipped_gun, _gs().WEAPONS["akm"])
	var ganim: String = str(gspec.get("anim", "rifle"))
	if target_anim == "":
		if _mode == "lobby" or _vault_tab == "guns":
			match ganim:
				"katana": target_anim = "katana_ready_pro"
				"pan":    target_anim = "pan_ready_pro"
				"pistol": target_anim = "pistol_aim_pro"
				_:        target_anim = "rifle_aim_pro" if _vault_tab == "guns" and _mode == "vault" else "lobby_rifle_pro"
		else:
			target_anim = "unarmed_idle"
	if _anim_player.has_animation(target_anim):
		_anim_player.play(target_anim, 0.15)
	elif _anim_player.has_animation("unarmed_idle"):
		_anim_player.play("unarmed_idle", 0.15)
	if is_instance_valid(_weapon_socket):
		var hide_gun := _hero_anim_override.begins_with("emote_") or _hero_anim_override.begins_with("unarmed_") or _hero_anim_override == "medkit_heal"
		_weapon_socket.visible = (not hide_gun) and ((_mode == "lobby") or (_vault_tab == "guns") or (_hero_anim_override != ""))


func _build_top_bar() -> void:
	var bar := Control.new()
	bar.set_anchors_preset(Control.PRESET_TOP_WIDE)
	bar.custom_minimum_size = Vector2(0, 56)
	bar.mouse_filter = Control.MOUSE_FILTER_PASS
	add_child(bar)

	var grad := ColorRect.new()
	grad.set_anchors_preset(Control.PRESET_FULL_RECT)
	grad.color = Color(0.03, 0.05, 0.08, 0.65)
	grad.mouse_filter = Control.MOUSE_FILTER_IGNORE
	bar.add_child(grad)

	var hbox := HBoxContainer.new()
	hbox.position = Vector2(18, 10)
	hbox.add_theme_constant_override("separation", 10)
	bar.add_child(hbox)

	# Profile Badge
	var prof := PanelContainer.new()
	prof.custom_minimum_size = Vector2(195, 40)
	prof.add_theme_stylebox_override("panel", _style_box(Color(0.07, 0.10, 0.14, 0.92), Color(0.92, 0.70, 0.16), 2, 6))
	hbox.add_child(prof)
	var ph := HBoxContainer.new()
	ph.add_theme_constant_override("separation", 8)
	prof.add_child(ph)

	var av := ColorRect.new()
	av.custom_minimum_size = Vector2(32, 32)
	av.color = Color(0.75, 0.12, 0.16)
	ph.add_child(av)
	var av_l := Label.new()
	av_l.text = "V"
	av_l.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	av_l.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	av_l.set_anchors_preset(Control.PRESET_FULL_RECT)
	av.add_child(av_l)

	var ptxt := VBoxContainer.new()
	ptxt.add_theme_constant_override("separation", -2)
	ph.add_child(ptxt)
	var nl := Label.new()
	nl.text = _gs().player_name
	nl.add_theme_font_size_override("font_size", 13)
	ptxt.add_child(nl)
	var ll := Label.new()
	ll.text = "Lv.%d  -  HEROIC" % _gs().player_level
	ll.add_theme_font_size_override("font_size", 10)
	ll.add_theme_color_override("font_color", Color(0.95, 0.78, 0.28))
	ptxt.add_child(ll)

	# Gold Pill
	var gbox := PanelContainer.new()
	gbox.custom_minimum_size = Vector2(130, 36)
	gbox.add_theme_stylebox_override("panel", _style_box(Color(0.06, 0.08, 0.12, 0.88), Color(0.35, 0.45, 0.60), 1, 6))
	hbox.add_child(gbox)
	_gold_lbl = Label.new()
	_gold_lbl.text = "  GOLD  %s" % _fmt_num(_gs().gold_coins)
	_gold_lbl.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	_gold_lbl.add_theme_font_size_override("font_size", 13)
	_gold_lbl.add_theme_color_override("font_color", Color(1.0, 0.84, 0.25))
	gbox.add_child(_gold_lbl)

	# Diamond Pill
	var dbox := PanelContainer.new()
	dbox.custom_minimum_size = Vector2(135, 36)
	dbox.add_theme_stylebox_override("panel", _style_box(Color(0.06, 0.08, 0.12, 0.88), Color(0.35, 0.45, 0.60), 1, 6))
	hbox.add_child(dbox)
	_diam_lbl = Label.new()
	_diam_lbl.text = "  GEM  %s +" % _fmt_num(_gs().diamonds)
	_diam_lbl.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	_diam_lbl.add_theme_font_size_override("font_size", 13)
	_diam_lbl.add_theme_color_override("font_color", Color(0.45, 0.86, 1.0))
	dbox.add_child(_diam_lbl)

	# Toast Notification Pill (Top Center)
	_toast_lbl = Label.new()
	_toast_lbl.visible = false
	_toast_lbl.anchor_left = 0.5
	_toast_lbl.anchor_right = 0.5
	_toast_lbl.offset_left = -220
	_toast_lbl.offset_right = 220
	_toast_lbl.offset_top = 64
	_toast_lbl.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	_toast_lbl.add_theme_font_size_override("font_size", 14)
	_toast_lbl.add_theme_color_override("font_color", Color(1.0, 0.90, 0.40))
	add_child(_toast_lbl)


func _fmt_num(n: int) -> String:
	var s := str(n)
	var out := ""
	var cnt := 0
	for i in range(s.length() - 1, -1, -1):
		if cnt > 0 and cnt % 3 == 0:
			out = "," + out
		out = s[i] + out
		cnt += 1
	return out


func _build_lobby_ui() -> void:
	_lobby_layer = Control.new()
	_lobby_layer.set_anchors_preset(Control.PRESET_FULL_RECT)
	_lobby_layer.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(_lobby_layer)

	# Top-Right Utility Row
	var util := HBoxContainer.new()
	util.anchor_left = 1.0; util.anchor_right = 1.0
	util.offset_left = -220; util.offset_right = -18; util.offset_top = 12
	util.add_theme_constant_override("separation", 6)
	_lobby_layer.add_child(util)
	for lbl in ["SQUAD", "MAIL", "SET", "5G"]:
		util.add_child(_make_btn(lbl, Vector2(46, 32), Color(0.08, 0.11, 0.16, 0.88), Color(0.35, 0.48, 0.65),
			func(): _show_toast("DHAKA SERVER ONLINE (28ms)"), 11, Color(0.85, 0.92, 1.0)))

	# Brand Logo Left below Header
	var logo := VBoxContainer.new()
	logo.position = Vector2(20, 68)
	logo.add_theme_constant_override("separation", -4)
	_lobby_layer.add_child(logo)
	var t1 := Label.new()
	t1.text = "DHAKA"
	t1.add_theme_font_size_override("font_size", 36)
	t1.add_theme_color_override("font_color", Color.WHITE)
	logo.add_child(t1)
	var t2 := Label.new()
	t2.text = "LAST SURVIVOR"
	t2.add_theme_font_size_override("font_size", 24)
	t2.add_theme_color_override("font_color", Color(0.98, 0.18, 0.22))
	logo.add_child(t2)
	var t3 := Label.new()
	t3.text = "SURVIVE  •  FIGHT  •  REBUILD"
	t3.add_theme_font_size_override("font_size", 10)
	t3.add_theme_color_override("font_color", Color(0.82, 0.86, 0.94))
	logo.add_child(t3)

	# Left Rail Buttons
	var nav := VBoxContainer.new()
	nav.position = Vector2(20, 152)
	nav.add_theme_constant_override("separation", 6)
	_lobby_layer.add_child(nav)

	var rail := [
		["PLAY",        true,  func(): _start_match()],
		["STORE",       false, func(): _open_vault_tab("top")],
		["LUCK ROYALE", false, func(): _open_vault_tab("top")],
		["CHARACTER",   false, func(): _open_vault_tab("chars")],
		["VAULT",       false, func(): _open_vault_tab("top")],
		["PET",         false, func(): _toggle_pet()],
		["WEAPON",      false, func(): _open_vault_tab("guns")],
		["CRAFT",       false, func(): _open_vault_tab("head")],
		["RANK",        false, func(): _show_toast("SEASON RANK: HEROIC TOP 2% - DHAKA")],
	]
	for item in rail:
		var lbl: String = item[0]
		var gold: bool = item[1]
		var cb: Callable = item[2]
		if gold:
			nav.add_child(_make_btn("  ▶  " + lbl, Vector2(182, 42), Color(0.96, 0.72, 0.14), Color(1.0, 0.92, 0.55), cb, 16, Color(0.08, 0.06, 0.02), 2))
		else:
			nav.add_child(_make_btn("  " + lbl, Vector2(174, 38), Color(0.07, 0.10, 0.15, 0.86), Color(0.32, 0.44, 0.60, 0.7), cb, 13, Color(0.92, 0.95, 1.0)))

	# Bottom-Left World Chat Pill
	var chat := PanelContainer.new()
	chat.anchor_top = 1.0; chat.anchor_bottom = 1.0
	chat.offset_left = 20; chat.offset_right = 265; chat.offset_top = -102; chat.offset_bottom = -68
	chat.add_theme_stylebox_override("panel", _style_box(Color(0.06, 0.09, 0.13, 0.86), Color(0.34, 0.48, 0.65), 1, 6))
	_lobby_layer.add_child(chat)
	var clbl := Label.new()
	clbl.text = "  [World] RAKIB_HU: Team Invite"
	clbl.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	clbl.add_theme_font_size_override("font_size", 12)
	chat.add_child(clbl)

	# Right-Top Event + Daily Rewards
	var right_top := VBoxContainer.new()
	right_top.anchor_left = 1.0; right_top.anchor_right = 1.0
	right_top.offset_left = -225; right_top.offset_right = -18; right_top.offset_top = 74
	right_top.add_theme_constant_override("separation", 10)
	_lobby_layer.add_child(right_top)

	var ev_btn := _make_btn("12-31 DEC | 14d 07h\nBANGLADESH\nSURVIVAL EVENT", Vector2(205, 76),
		Color(0.07, 0.11, 0.18, 0.90), Color(0.35, 0.65, 0.95),
		func(): _show_toast("BANGLADESH SURVIVAL EVENT: UNLOCK SHADOW REBEL"), 12, Color(1.0, 0.85, 0.35), 2)
	right_top.add_child(ev_btn)

	var rew_btn := _make_btn("DAILY REWARDS  [!]\n+1,000 GOLD CLAIM", Vector2(180, 56),
		Color(0.18, 0.10, 0.32, 0.90), Color(0.75, 0.38, 1.0),
		func():
			_gs().gold_coins += 1000
			_gold_lbl.text = "  GOLD  %s" % _fmt_num(_gs().gold_coins)
			_show_toast("CLAIMED +1,000 GOLD!"), 12, Color(1.0, 0.86, 0.38), 2)
	right_top.add_child(rew_btn)

	# Right-Bottom Map Selector + Glowing Gold START Button
	var map_btn := _make_btn("BATTLE ROYALE\nDhaka Map (Verdant Ridge)", Vector2(245, 58),
		Color(0.07, 0.12, 0.20, 0.92), Color(0.35, 0.72, 1.0),
		func(): _show_toast("MAP: DHAKA VERDANT RIDGE 2.0 (100% READY)"), 13, Color.WHITE, 2)
	map_btn.anchor_left = 1.0; map_btn.anchor_right = 1.0; map_btn.anchor_top = 1.0; map_btn.anchor_bottom = 1.0
	map_btn.offset_left = -265; map_btn.offset_right = -18; map_btn.offset_top = -152; map_btn.offset_bottom = -92
	_lobby_layer.add_child(map_btn)

	var start_btn := _make_btn("START", Vector2(245, 66),
		Color(0.96, 0.72, 0.12), Color(1.0, 0.95, 0.65),
		func(): _start_match(), 28, Color(0.08, 0.06, 0.02), 3)
	start_btn.anchor_left = 1.0; start_btn.anchor_right = 1.0; start_btn.anchor_top = 1.0; start_btn.anchor_bottom = 1.0
	start_btn.offset_left = -265; start_btn.offset_right = -18; start_btn.offset_top = -82; start_btn.offset_bottom = -16
	_lobby_layer.add_child(start_btn)

	# Bottom Tab Strip
	var bot := HBoxContainer.new()
	bot.anchor_top = 1.0; bot.anchor_bottom = 1.0
	bot.offset_left = 110; bot.offset_top = -44; bot.offset_bottom = -12
	bot.add_theme_constant_override("separation", 22)
	_lobby_layer.add_child(bot)
	for bt in ["HEADQUARTER", "LOADOUT", "MISSIONS", "ACHIEVEMENTS"]:
		var bcb := func():
			if bt == "LOADOUT":
				_open_vault_tab("guns")
			else:
				_show_toast("%s READY" % bt)
		bot.add_child(_make_btn(bt, Vector2(126, 30), Color(0.06, 0.08, 0.12, 0.65), Color(0.3, 0.4, 0.55, 0.4), bcb, 12, Color(0.90, 0.94, 1.0)))


func _build_vault_ui() -> void:
	_vault_layer = Control.new()
	_vault_layer.set_anchors_preset(Control.PRESET_FULL_RECT)
	_vault_layer.visible = false
	_vault_layer.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(_vault_layer)

	# Top-Right VAULT Pill + Close 'X'
	var tr := HBoxContainer.new()
	tr.anchor_left = 1.0; tr.anchor_right = 1.0
	tr.offset_left = -185; tr.offset_right = -16; tr.offset_top = 10
	tr.add_theme_constant_override("separation", 8)
	_vault_layer.add_child(tr)
	tr.add_child(_make_btn("VAULT", Vector2(114, 38), Color(0.08, 0.11, 0.16, 0.92), Color(0.55, 0.68, 0.85), func(): pass, 15, Color.WHITE, 1))
	tr.add_child(_make_btn("X", Vector2(44, 38), Color(0.14, 0.08, 0.12, 0.92), Color(0.95, 0.35, 0.40), func(): _set_mode("lobby"), 16, Color.WHITE, 2))

	# Graffiti Title Top-Right over Grid
	var gtitle := Label.new()
	gtitle.anchor_left = 1.0; gtitle.anchor_right = 1.0
	gtitle.offset_left = -465; gtitle.offset_right = -90; gtitle.offset_top = 64
	gtitle.text = "DHAKA LAST SURVIVOR"
	gtitle.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	gtitle.add_theme_font_size_override("font_size", 22)
	gtitle.add_theme_color_override("font_color", Color(0.98, 0.24, 0.28))
	_vault_layer.add_child(gtitle)

	# Left Category List
	var lnav := VBoxContainer.new()
	lnav.position = Vector2(18, 78)
	lnav.add_theme_constant_override("separation", 8)
	_vault_layer.add_child(lnav)

	var cats := [
		["FASHION",   "top"],
		["WEAPONS",   "guns"],
		["VEHICLES",  "vehicles"],
		["EMOTES",    "anim"],
		["HEAD/MASK", "head"],
		["WINGS/BAG", "back"],
		["JACKET 3D", "jacket_3d"],
		["CHARACTER", "chars"],
	]
	lnav.add_theme_constant_override("separation", 6)
	for c in cats:
		var cname: String = c[0]; var ctab: String = c[1]
		var btn := _make_btn(cname, Vector2(188, 46), Color(0.07, 0.09, 0.14, 0.86), Color(0.35, 0.45, 0.60, 0.55),
			func(): _open_vault_tab(ctab), 14)
		lnav.add_child(btn)
		_left_cat_btns[ctab] = btn

	# Bottom-Left Bundle Card
	var bcard := PanelContainer.new()
	bcard.anchor_top = 1.0; bcard.anchor_bottom = 1.0
	bcard.offset_left = 220; bcard.offset_right = 450; bcard.offset_top = -126; bcard.offset_bottom = -18
	bcard.add_theme_stylebox_override("panel", _style_box(Color(0.09, 0.08, 0.18, 0.90), Color(0.55, 0.35, 0.92), 1, 8))
	_vault_layer.add_child(bcard)
	var bv := VBoxContainer.new()
	bcard.add_child(bv)
	_bundle_bar = ColorRect.new()
	_bundle_bar.custom_minimum_size = Vector2(0, 26)
	_bundle_bar.color = Color(0.48, 0.18, 0.82)
	bv.add_child(_bundle_bar)
	_bundle_title_lbl = Label.new()
	_bundle_title_lbl.text = "  Shadow Rebel Bundle"
	_bundle_title_lbl.add_theme_font_size_override("font_size", 14)
	_bundle_bar.add_child(_bundle_title_lbl)
	_bundle_desc_lbl = Label.new()
	_bundle_desc_lbl.text = " Open to equip full bundle!\n Compatible: Universal 2+2"
	_bundle_desc_lbl.add_theme_font_size_override("font_size", 12)
	_bundle_desc_lbl.add_theme_color_override("font_color", Color(0.86, 0.88, 0.96))
	bv.add_child(_bundle_desc_lbl)

	# Pedestal Toggle Pills (Hide/Show Mask, Halo Helm, Reset View)
	var toggles := HBoxContainer.new()
	toggles.anchor_left = 0.5; toggles.anchor_right = 0.5; toggles.anchor_top = 1.0; toggles.anchor_bottom = 1.0
	toggles.offset_left = 10; toggles.offset_right = 150; toggles.offset_top = -138; toggles.offset_bottom = -100
	toggles.add_theme_constant_override("separation", 6)
	_vault_layer.add_child(toggles)
	toggles.add_child(_make_btn("MASK", Vector2(54, 34), Color(0.10, 0.12, 0.18, 0.9), Color(0.55, 0.65, 0.85),
		func():
			_gs().set_slot("head", "none" if _gs().equipped_head == "shadow_mask" else "shadow_mask")
			_rebuild_3d_hero_and_pet(), 11))
	toggles.add_child(_make_btn("HELM", Vector2(54, 34), Color(0.10, 0.12, 0.18, 0.9), Color(0.25, 0.85, 1.0),
		func():
			_gs().set_slot("head", "none" if _gs().equipped_head == "halo_helm" else "halo_helm")
			_rebuild_3d_hero_and_pet(), 11))

	# Right 3x3 Fashion Grid Panel
	var grid_panel := PanelContainer.new()
	grid_panel.anchor_left = 1.0; grid_panel.anchor_right = 1.0
	grid_panel.offset_left = -468; grid_panel.offset_right = -90; grid_panel.offset_top = 110; grid_panel.offset_bottom = 550
	grid_panel.add_theme_stylebox_override("panel", _style_box(Color(0.05, 0.07, 0.11, 0.62), Color(0.35, 0.45, 0.62, 0.5), 1, 8))
	_vault_layer.add_child(grid_panel)

	var scroll := ScrollContainer.new()
	scroll.set_anchors_preset(Control.PRESET_FULL_RECT)
	grid_panel.add_child(scroll)

	_grid_container = GridContainer.new()
	_grid_container.columns = 3
	_grid_container.add_theme_constant_override("h_separation", 8)
	_grid_container.add_theme_constant_override("v_separation", 8)
	scroll.add_child(_grid_container)

	# Far-Right Vertical Slot Rail
	var rrail := VBoxContainer.new()
	rrail.anchor_left = 1.0; rrail.anchor_right = 1.0
	rrail.offset_left = -80; rrail.offset_right = -14; rrail.offset_top = 110
	rrail.add_theme_constant_override("separation", 5)
	_vault_layer.add_child(rrail)

	var slots := [
		["TOP",   "top"],
		["PANTS", "pants"],
		["SHOES", "shoes"],
		["HEAD",  "head"],
		["WINGS", "back"],
		["JACKET","jacket_3d"],
		["GUNS",  "guns"],
		["CARS",  "vehicles"],
		["EMOTE", "anim"],
	]
	for s in slots:
		var sn: String = s[0]; var sk: String = s[1]
		var sb := _make_btn(sn, Vector2(66, 44), Color(0.07, 0.10, 0.15, 0.88), Color(0.35, 0.45, 0.62),
			func(): _open_vault_tab(sk), 11)
		rrail.add_child(sb)
		_slot_btns[sk] = sb

	# Bottom-Right Equip & Deploy CTA
	var deploy_btn := _make_btn("DEPLOY TO MATCH ▶", Vector2(376, 46),
		Color(0.96, 0.72, 0.14), Color(1.0, 0.94, 0.60),
		func(): _start_match(), 16, Color(0.08, 0.06, 0.02), 2)
	deploy_btn.anchor_left = 1.0; deploy_btn.anchor_right = 1.0; deploy_btn.anchor_top = 1.0; deploy_btn.anchor_bottom = 1.0
	deploy_btn.offset_left = -466; deploy_btn.offset_right = -90; deploy_btn.offset_top = -62; deploy_btn.offset_bottom = -16
	_vault_layer.add_child(deploy_btn)


func _set_mode(m: String) -> void:
	_mode = m
	_lobby_layer.visible = (m == "lobby")
	_vault_layer.visible = (m == "vault")
	_bg_rect.texture = _tex_lobby_bg if m == "lobby" else _tex_vault_bg
	if is_instance_valid(_pet_node):
		_pet_node.visible = (m == "lobby" and _gs().equipped_pet == "cyber_wolf")
	if is_instance_valid(_vehicle_node):
		_vehicle_node.visible = (m == "vault" and _vault_tab == "vehicles")
	if is_instance_valid(_hero_model):
		_hero_model.visible = not (m == "vault" and _vault_tab == "vehicles")
	if is_instance_valid(_hero_pivot):
		_hero_pivot.position.x = 0.0 if m == "lobby" else -0.34
		if m != "vault" or _vault_tab != "vehicles":
			_hero_yaw = 0.14
	if is_instance_valid(_pedestal_ring):
		_pedestal_ring.visible = (m == "vault")
	_hero_anim_override = ""
	_play_appropriate_anim()
	if m == "vault":
		_refresh_vault_grid()


func _open_vault_tab(tab: String) -> void:
	_vault_tab = tab
	_set_mode("vault")


func _toggle_pet() -> void:
	_gs().set_slot("pet", "none" if _gs().equipped_pet == "cyber_wolf" else "cyber_wolf")
	_rebuild_3d_hero_and_pet()
	_show_toast("CYBER WOLF PET: %s" % ("ACTIVE" if _gs().equipped_pet == "cyber_wolf" else "HIDDEN"))


func _refresh_vault_grid() -> void:
	for c in _grid_container.get_children():
		c.queue_free()

	for k in _slot_btns.keys():
		var act: bool = (k == _vault_tab)
		_slot_btns[k].add_theme_stylebox_override("normal",
			_style_box(Color(0.96, 0.72, 0.14) if act else Color(0.07, 0.10, 0.15, 0.88),
				Color(1.0, 0.94, 0.60) if act else Color(0.35, 0.45, 0.62), 2 if act else 1, 6))
		_slot_btns[k].add_theme_color_override("font_color", Color(0.08, 0.06, 0.02) if act else Color.WHITE)

	for k in _left_cat_btns.keys():
		var act: bool = (k == _vault_tab)
		_left_cat_btns[k].add_theme_stylebox_override("normal",
			_style_box(Color(0.96, 0.72, 0.14) if act else Color(0.07, 0.09, 0.14, 0.86),
				Color(1.0, 0.94, 0.60) if act else Color(0.35, 0.45, 0.60, 0.55), 2 if act else 1, 6))
		_left_cat_btns[k].add_theme_color_override("font_color", Color(0.08, 0.06, 0.02) if act else Color.WHITE)

	var st: Dictionary = _gs().get_style_dict(_gs().equipped_top)
	_bundle_title_lbl.text = "  %s Bundle" % st["name"]
	_bundle_bar.color = st["rarity_col"].darkened(0.25)

	if _vault_tab in ["top", "pants", "shoes"]:
		for item in _gs().FASHION_STYLES:
			var sid: String = item["id"]
			var cur: String = _gs().equipped_top if _vault_tab == "top" else (_gs().equipped_pants if _vault_tab == "pants" else _gs().equipped_shoes)
			var eq: bool = (cur == sid)
			_grid_container.add_child(_build_fashion_card(item, eq, func():
				if _vault_tab == "top":
					_gs().apply_bundle(sid)
				else:
					_gs().set_slot(_vault_tab, sid)
				_rebuild_3d_hero_and_pet()
				_refresh_vault_grid()
				_show_toast("EQUIPPED: %s" % item["name"])))
	elif _vault_tab == "chars":
		for cid in ["male1", "male2", "fem1", "fem2"]:
			var cs: Dictionary = _gs().CHARACTERS[cid]
			var eq: bool = (_gs().selected_character == cid)
			var c_col := Color(0.95, 0.75, 0.25) if cs["gender"] == "M" else Color(0.95, 0.45, 0.75)
			_grid_container.add_child(_build_thumb_card(cs["name"], cs["tag"], "res://assets/ui/cards/char_%s.png" % cid, c_col, eq, func():
				_gs().set_slot("character", cid)
				_rebuild_3d_hero_and_pet()
				_refresh_vault_grid()
				_show_toast("CHARACTER: %s" % cs["name"])))
	elif _vault_tab == "head":
		for hid in ["none", "geisha_mask", "oni_mask", "tactical_helm", "sunglasses", "spiky_hair", "shadow_mask", "halo_helm"]:
			var hi: Dictionary = _gs().HEAD_ITEMS[hid]
			var eq: bool = (_gs().equipped_head == hid)
			var h_img := "res://assets/ui/cards/head_%s.png" % hid if hid != "none" and hid != "shadow_mask" else ""
			_grid_container.add_child(_build_thumb_card(hi["name"], hi["sub"], h_img, hi["col"], eq, func():
				_gs().set_slot("head", hid)
				_rebuild_3d_hero_and_pet()
				_refresh_vault_grid()
				_show_toast("HEADGEAR: %s" % hi["name"])))
	elif _vault_tab == "back":
		for bid in ["none", "cyber_wings", "backpack"]:
			var bi: Dictionary = _gs().BACK_ITEMS[bid]
			var eq: bool = (_gs().equipped_back == bid)
			var b_img := "res://assets/ui/cards/back_%s.png" % bid if bid != "none" else ""
			_grid_container.add_child(_build_thumb_card(bi["name"], bi["sub"], b_img, bi["col"], eq, func():
				_gs().set_slot("back", bid)
				_rebuild_3d_hero_and_pet()
				_refresh_vault_grid()
				_show_toast("BACK GEAR: %s" % bi["name"])))
	elif _vault_tab == "jacket_3d":
		for jid in ["none", "puffer_jacket", "hoodie_3d"]:
			var ji: Dictionary = _gs().JACKET_ITEMS[jid]
			var eq: bool = (_gs().equipped_jacket_3d == jid)
			var j_img := "res://assets/ui/cards/jac_%s.png" % jid if jid != "none" else ""
			_grid_container.add_child(_build_thumb_card(ji["name"], ji["sub"], j_img, ji["col"], eq, func():
				_gs().set_slot("jacket_3d", jid)
				_rebuild_3d_hero_and_pet()
				_refresh_vault_grid()
				_show_toast("3D JACKET: %s" % ji["name"])))
	elif _vault_tab == "guns":
		# Show 5 Animated Evo Weapon Skins first, then ALL 12 real 3D Weapons!
		for skid in ["classic", "dragon_flame", "cyber_volt", "pharaoh_gold", "neon_violet"]:
			var sk: Dictionary = _gs().WEAPON_SKINS[skid]
			var eq_s: bool = (_gs().equipped_gun_skin == skid)
			_grid_container.add_child(_build_thumb_card(sk["name"], "EVO SKIN", "res://assets/ui/cards/gskin_%s.png" % skid, sk["glow"], eq_s, func():
				_gs().set_slot("gun_skin", skid)
				_rebuild_3d_hero_and_pet()
				_refresh_vault_grid()
				_show_toast("SKIN VFX: %s" % sk["name"])))
		for gid in _gs().WEAPON_LIST:
			var wg: Dictionary = _gs().WEAPONS[gid]
			var eq: bool = (_gs().equipped_gun == gid)
			var cur_skin: Dictionary = _gs().WEAPON_SKINS.get(_gs().equipped_gun_skin, _gs().WEAPON_SKINS["dragon_flame"])
			_grid_container.add_child(_build_thumb_card(wg["name"], "%s | DMG %d" % [wg["cat"], int(wg["dmg"])], "res://assets/ui/cards/gun_%s.png" % gid, cur_skin["glow"], eq, func():
				_gs().set_slot("gun", gid)
				_hero_anim_override = ""
				_rebuild_3d_hero_and_pet()
				_refresh_vault_grid()
				_show_toast("ARMED: %s" % wg["name"])))
	elif _vault_tab == "vehicles":
		for vid in ["skyline_gtr", "supra_a80", "humvee_jeep", "moto_bike", "ff_pickup"]:
			var vi: Dictionary = _gs().VEHICLES[vid]
			var eq: bool = (_gs().equipped_vehicle == vid)
			_grid_container.add_child(_build_thumb_card(vi["name"], "%s | %d KM/H" % [vi["sub"], int(vi["speed"] * 3.2)], "res://assets/ui/cards/veh_%s.png" % vid, vi["col"], eq, func():
				_gs().set_slot("vehicle", vid)
				_rebuild_3d_hero_and_pet()
				_refresh_vault_grid()
				_show_toast("VEHICLE: %s" % vi["name"])))
		for vsk in ["classic", "cyber_cyan", "crimson_flame", "evo_gold", "neon_violet"]:
			var vs: Dictionary = _gs().VEHICLE_SKINS[vsk]
			var eq_vs: bool = (_gs().equipped_vehicle_skin == vsk)
			_grid_container.add_child(_build_thumb_card(vs["name"], "CAR SKIN", "res://assets/ui/cards/vskin_%s.png" % vsk, vs["glow"], eq_vs, func():
				_gs().set_slot("vehicle_skin", vsk)
				_rebuild_3d_hero_and_pet()
				_refresh_vault_grid()
				_show_toast("CAR SKIN: %s" % vs["name"])))
	elif _vault_tab == "anim":
		for em in _gs().EMOTES:
			var eq: bool = (_hero_anim_override == em["id"])
			_grid_container.add_child(_build_text_card(em["name"], em["sub"], em["col"], eq, func():
				_hero_anim_override = em["id"]
				_play_appropriate_anim()
				_refresh_vault_grid()
				_show_toast("EMOTE: %s" % em["name"])))
		for a in [
			["rifle_aim_pro",    "Rifle Aim",    "2-BONE IK"],
			["katana_ready_pro", "Katana Guard", "SAMURAI"],
			["katana_slash_pro", "Katana Slash", "MELEE ARC"],
			["lobby_rifle_pro",  "Lobby Ready",  "HERO HOLD"],
			["medkit_heal",      "Medkit Heal",  "ACTION"],
		]:
			var eq: bool = (_hero_anim_override == a[0])
			_grid_container.add_child(_build_text_card(a[1], a[2], Color(0.35, 0.88, 1.0), eq, func():
				_hero_anim_override = a[0]
				_play_appropriate_anim()
				_refresh_vault_grid()))


func _build_fashion_card(item: Dictionary, equipped: bool, cb: Callable) -> Control:
	var btn := Button.new()
	btn.focus_mode = Control.FOCUS_NONE
	btn.custom_minimum_size = Vector2(116, 134)
	btn.add_theme_stylebox_override("normal", _style_box(Color(0.08, 0.10, 0.15, 0.94), Color(1.0, 0.82, 0.22) if equipped else Color(0.28, 0.35, 0.48), 3 if equipped else 1, 6))
	btn.add_theme_stylebox_override("hover", _style_box(Color(0.14, 0.17, 0.24, 0.96), Color(1.0, 0.88, 0.45), 2, 6))
	btn.pressed.connect(cb)

	var vbox := VBoxContainer.new()
	vbox.set_anchors_preset(Control.PRESET_FULL_RECT)
	vbox.mouse_filter = Control.MOUSE_FILTER_IGNORE
	btn.add_child(vbox)

	var img := TextureRect.new()
	img.custom_minimum_size = Vector2(110, 108)
	img.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	img.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_CENTERED
	img.texture = load(item["card_img"]) as Texture2D
	img.mouse_filter = Control.MOUSE_FILTER_IGNORE
	vbox.add_child(img)

	var lbl := Label.new()
	lbl.text = item["name"]
	lbl.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	lbl.add_theme_font_size_override("font_size", 10)
	lbl.mouse_filter = Control.MOUSE_FILTER_IGNORE
	vbox.add_child(lbl)

	var rbar := ColorRect.new()
	rbar.custom_minimum_size = Vector2(0, 5)
	rbar.color = item["rarity_col"]
	rbar.mouse_filter = Control.MOUSE_FILTER_IGNORE
	vbox.add_child(rbar)

	if equipped:
		var tick := Label.new()
		tick.text = "✓"
		tick.position = Vector2(92, 6)
		tick.add_theme_font_size_override("font_size", 15)
		tick.add_theme_color_override("font_color", Color(1.0, 0.86, 0.22))
		tick.mouse_filter = Control.MOUSE_FILTER_IGNORE
		btn.add_child(tick)
	return btn


func _build_thumb_card(title: String, sub: String, img_path: String, col: Color, equipped: bool, cb: Callable) -> Control:
	if img_path == "" or not ResourceLoader.exists(img_path):
		return _build_text_card(title, sub, col, equipped, cb)
	var tex := load(img_path) as Texture2D
	if not tex:
		return _build_text_card(title, sub, col, equipped, cb)
	var btn := Button.new()
	btn.focus_mode = Control.FOCUS_NONE
	btn.custom_minimum_size = Vector2(116, 134)
	btn.add_theme_stylebox_override("normal", _style_box(Color(0.08, 0.10, 0.15, 0.94), Color(1.0, 0.82, 0.22) if equipped else col.darkened(0.25), 3 if equipped else 1, 6))
	btn.add_theme_stylebox_override("hover", _style_box(Color(0.14, 0.18, 0.26, 0.96), col, 2, 6))
	btn.pressed.connect(cb)

	var vbox := VBoxContainer.new()
	vbox.set_anchors_preset(Control.PRESET_FULL_RECT)
	vbox.mouse_filter = Control.MOUSE_FILTER_IGNORE
	btn.add_child(vbox)

	var img := TextureRect.new()
	img.custom_minimum_size = Vector2(110, 96)
	img.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	img.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_CENTERED
	img.texture = tex
	img.mouse_filter = Control.MOUSE_FILTER_IGNORE
	vbox.add_child(img)

	var lbl := Label.new()
	lbl.text = title
	lbl.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	lbl.add_theme_font_size_override("font_size", 10)
	lbl.mouse_filter = Control.MOUSE_FILTER_IGNORE
	vbox.add_child(lbl)

	var rbar := ColorRect.new()
	rbar.custom_minimum_size = Vector2(0, 5)
	rbar.color = col
	rbar.mouse_filter = Control.MOUSE_FILTER_IGNORE
	vbox.add_child(rbar)

	if equipped:
		var tick := Label.new()
		tick.text = "✓"
		tick.position = Vector2(92, 4)
		tick.add_theme_font_size_override("font_size", 15)
		tick.add_theme_color_override("font_color", Color(1.0, 0.86, 0.22))
		tick.mouse_filter = Control.MOUSE_FILTER_IGNORE
		btn.add_child(tick)
	return btn


func _build_text_card(title: String, sub: String, col: Color, equipped: bool, cb: Callable) -> Control:
	var btn := Button.new()
	btn.focus_mode = Control.FOCUS_NONE
	btn.custom_minimum_size = Vector2(116, 134)
	btn.text = "%s\n\n%s%s" % [title, sub, "\n[✓ EQUIPPED]" if equipped else ""]
	btn.add_theme_font_size_override("font_size", 12)
	btn.add_theme_color_override("font_color", Color(1.0, 0.90, 0.35) if equipped else Color.WHITE)
	btn.add_theme_stylebox_override("normal", _style_box(Color(0.08, 0.10, 0.15, 0.94), Color(1.0, 0.82, 0.22) if equipped else col.darkened(0.25), 3 if equipped else 1, 6))
	btn.add_theme_stylebox_override("hover", _style_box(Color(0.14, 0.18, 0.26, 0.96), col, 2, 6))
	btn.pressed.connect(cb)
	return btn


func _start_match() -> void:
	_gs().save_loadout()
	get_tree().change_scene_to_file("res://scenes/main.tscn")
