extends CanvasLayer
## Free Fire / PUBG Mobile style Battle Royale HUD (100% English):
## Dynamic floating joystick with Sprint Lock, Compass, Minimap, Weapon Cards,
## Crouch / Prone / Jump / Scope / Fire / Reload, Medkit / Drink, Grenade / Gloo Wall, and Proximity Pickup.

@export var player_path: NodePath
@export var car_path: NodePath

var _player: Node3D
var _car: Node3D

var _status_label: Label
var _alive_label: Label
var _compass_label: Label
var _toast_label: Label
var _crosshair: Control
var _hitmarker: Control
var _dmg_flash: ColorRect
var _minimap_panel: Control
var _minimap_btn: Button
var _minimap_tex_rect: TextureRect
var _player_dot: ColorRect
var _player_arrow: Polygon2D
var _minimap_poi_lbl: Label
var _poi_dots: Array[ColorRect] = []
var _bot_dots: Array[ColorRect] = []
var _map_expanded: bool = false
var _hud_slow_timer: float = 0.0
var _poi_scroll: ScrollContainer

# Floating / Dynamic Joystick state
var _joy_touch_id: int = -1
var _look_touch_id: int = -1
var _joy_default_center := Vector2(150.0, 535.0)
var _joy_center := Vector2(150.0, 535.0)
var _joy_radius := 68.0
var _joy_ring: Panel
var _joy_knob: Panel
var _sprint_lock_pill: PanelContainer
var _sprint_lock_lbl: Label

# HUD Dynamic Controls
var _hp_bar: ProgressBar
var _hp_lbl: Label
var _ep_bar: ProgressBar
var _cast_panel: PanelContainer
var _cast_bar: ProgressBar
var _cast_lbl: Label

var _slot_fist_btn: Button
var _slot_pistol_btn: Button
var _slot_m4_btn: Button
var _slot_katana_btn: Button
var _medkit_btn: Button
var _drink_btn: Button
var _reload_btn: Button
var _grenade_btn: Button
var _wall_btn: Button

var _crouch_btn: Button
var _prone_btn: Button
var _scope_btn: Button
var _sprint_btn: Button
var _pickup_btn: Button
var _car_btn: Button
var _drop_btn: Button
var _drop_alt_lbl: Label
var _combat_group: Control
var _left_combat_group: Control

const POIS := [
	{"name": "Verdant Hollow", "pos": Vector3(30.0, 24.0, 295.0)},
	{"name": "Summit Citadel", "pos": Vector3(160.0, 68.0, -220.0)},
	{"name": "Skyline Airfield", "pos": Vector3(420.0, 24.0, -440.0)},
	{"name": "Hydro Dam", "pos": Vector3(-350.0, 22.0, -350.0)},
	{"name": "Training Yard", "pos": Vector3(-260.0, 21.0, 120.0)},
	{"name": "Port Coral", "pos": Vector3(-580.0, 14.0, 640.0)},
	{"name": "Ironworks", "pos": Vector3(-160.0, 20.0, 560.0)},
	{"name": "Terrace Farms", "pos": Vector3(520.0, 37.0, 40.0)},
	{"name": "Cliff Ruins", "pos": Vector3(-640.0, 53.0, -60.0)},
	{"name": "Beacon Crag", "pos": Vector3(740.0, 26.0, -560.0)},
]


func _ready() -> void:
	_player = get_node_or_null(player_path)
	_car = get_node_or_null(car_path)
	_build_ui()


func _make_round_style(bg: Color, border: Color, bw: int = 2, radius: int = 999) -> StyleBoxFlat:
	var sb := StyleBoxFlat.new()
	sb.bg_color = bg
	sb.border_color = border
	sb.set_border_width_all(bw)
	sb.set_corner_radius_all(radius)
	return sb


func _make_btn(label: String, size: Vector2, bg: Color, border: Color, cb: Callable, font_sz: int = 13, radius: int = 12) -> Button:
	var b := Button.new()
	b.text = label
	b.focus_mode = Control.FOCUS_NONE
	b.custom_minimum_size = size
	b.size = size
	b.add_theme_font_size_override("font_size", font_sz)
	b.add_theme_stylebox_override("normal", _make_round_style(bg, border, 2, radius))
	b.add_theme_stylebox_override("hover", _make_round_style(bg.lightened(0.12), border, 2, radius))
	b.add_theme_stylebox_override("pressed", _make_round_style(bg.darkened(0.15), Color.WHITE, 2, radius))
	b.pressed.connect(cb)
	return b


func _wire_hold_fire_btn(b: Button) -> void:
	b.button_down.connect(func():
		if _player:
			_player.set("touch_fire_held", true)
			_player.fire_pistol()
	)
	b.button_up.connect(func():
		if _player:
			_player.set("touch_fire_held", false)
	)
	b.gui_input.connect(func(ev: InputEvent):
		if ev is InputEventScreenDrag and _player and not _player.is_driving:
			_player.add_touch_look(ev.relative)
	)


func _build_ui() -> void:
	_dmg_flash = ColorRect.new()
	_dmg_flash.set_anchors_preset(Control.PRESET_FULL_RECT)
	_dmg_flash.color = Color(0.88, 0.08, 0.08, 0.0)
	_dmg_flash.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(_dmg_flash)

	# 1. Top-Left Status Card + Teleport Menu Toggle
	var top_left := HBoxContainer.new()
	top_left.position = Vector2(14, 12)
	top_left.add_theme_constant_override("separation", 8)
	add_child(top_left)

	var status_card := PanelContainer.new()
	status_card.add_theme_stylebox_override("panel", _make_round_style(Color(0.06, 0.08, 0.11, 0.72), Color(0.28, 0.36, 0.45, 0.7), 1, 8))
	top_left.add_child(status_card)

	_status_label = Label.new()
	_status_label.text = "Verdant Ridge BR"
	_status_label.add_theme_font_size_override("font_size", 12)
	status_card.add_child(_status_label)

	var poi_toggle := _make_btn("DROP / POI", Vector2(96, 34), Color(0.12, 0.16, 0.22, 0.85), Color(0.45, 0.65, 0.85), func():
		_poi_scroll.visible = not _poi_scroll.visible
	, 12, 8)
	top_left.add_child(poi_toggle)

	var alive_card := PanelContainer.new()
	alive_card.add_theme_stylebox_override("panel", _make_round_style(Color(0.06, 0.08, 0.11, 0.78), Color(0.95, 0.42, 0.28, 0.85), 1, 8))
	top_left.add_child(alive_card)
	_alive_label = Label.new()
	_alive_label.text = "ALIVE 25 | KILLS 0"
	_alive_label.add_theme_font_size_override("font_size", 12)
	_alive_label.add_theme_color_override("font_color", Color(1.0, 0.88, 0.55))
	alive_card.add_child(_alive_label)

	# Collapsible POI teleport bar
	_poi_scroll = ScrollContainer.new()
	_poi_scroll.position = Vector2(14, 56)
	_poi_scroll.size = Vector2(680, 42)
	_poi_scroll.visible = false
	add_child(_poi_scroll)

	var poi_bar := HBoxContainer.new()
	_poi_scroll.add_child(poi_bar)
	for poi in POIS:
		var target_pos: Vector3 = poi["pos"]
		var pbtn := _make_btn(poi["name"], Vector2(105, 32), Color(0.10, 0.14, 0.18, 0.88), Color(0.95, 0.75, 0.25), func():
			if _player: _player.teleport_to(target_pos)
			_poi_scroll.visible = false
		, 11, 6)
		poi_bar.add_child(pbtn)

	# 2. Top-Center Compass Strip
	var compass_panel := PanelContainer.new()
	compass_panel.set_anchors_preset(Control.PRESET_CENTER_TOP)
	compass_panel.offset_left = -150
	compass_panel.offset_right = 150
	compass_panel.offset_top = 10
	compass_panel.offset_bottom = 40
	compass_panel.mouse_filter = Control.MOUSE_FILTER_IGNORE
	compass_panel.add_theme_stylebox_override("panel", _make_round_style(Color(0.05, 0.07, 0.10, 0.68), Color(0.4, 0.5, 0.6, 0.55), 1, 8))
	add_child(compass_panel)

	_compass_label = Label.new()
	_compass_label.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	_compass_label.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	_compass_label.add_theme_font_size_override("font_size", 13)
	_compass_label.mouse_filter = Control.MOUSE_FILTER_IGNORE
	compass_panel.add_child(_compass_label)

	# 3. Top-Right Zoomed Local Minimap (tap to expand full map) + FLY Button
	_minimap_panel = Control.new()
	_minimap_panel.clip_contents = true
	_minimap_panel.set_anchors_preset(Control.PRESET_TOP_RIGHT)
	_minimap_panel.offset_left = -182
	_minimap_panel.offset_top = 12
	_minimap_panel.offset_right = -14
	_minimap_panel.offset_bottom = 180
	add_child(_minimap_panel)

	var mm_tex := load("res://assets/minimap_tactical_2048.png") as Texture2D
	_minimap_tex_rect = TextureRect.new()
	_minimap_tex_rect.texture = mm_tex
	_minimap_tex_rect.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	_minimap_tex_rect.stretch_mode = TextureRect.STRETCH_SCALE
	_minimap_tex_rect.size = Vector2(168.0 * 3.6, 168.0 * 3.6)
	_minimap_tex_rect.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_minimap_panel.add_child(_minimap_tex_rect)

	var mm_frame := Panel.new()
	mm_frame.set_anchors_preset(Control.PRESET_FULL_RECT)
	mm_frame.mouse_filter = Control.MOUSE_FILTER_IGNORE
	mm_frame.add_theme_stylebox_override("panel", _make_round_style(Color(0, 0, 0, 0), Color(0.85, 0.90, 0.96, 0.85), 2, 4))
	_minimap_panel.add_child(mm_frame)

	_player_arrow = Polygon2D.new()
	_player_arrow.polygon = PackedVector2Array([
		Vector2(0.0, -9.0),
		Vector2(6.0, 5.0),
		Vector2(0.0, 2.0),
		Vector2(-6.0, 5.0),
	])
	_player_arrow.color = Color(1.0, 0.94, 0.18, 0.98)
	_minimap_panel.add_child(_player_arrow)

	_player_dot = ColorRect.new()
	_player_dot.color = Color(1.0, 0.92, 0.15)
	_player_dot.size = Vector2(6, 6)
	_player_dot.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_player_dot.visible = false
	_minimap_panel.add_child(_player_dot)

	for _p in POIS:
		var pd := ColorRect.new()
		pd.color = Color(0.28, 0.92, 1.0, 0.90)
		pd.size = Vector2(6, 6)
		pd.mouse_filter = Control.MOUSE_FILTER_IGNORE
		_minimap_panel.add_child(pd)
		_poi_dots.append(pd)

	_minimap_poi_lbl = Label.new()
	_minimap_poi_lbl.set_anchors_preset(Control.PRESET_BOTTOM_WIDE)
	_minimap_poi_lbl.offset_top = -18
	_minimap_poi_lbl.offset_bottom = -2
	_minimap_poi_lbl.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	_minimap_poi_lbl.add_theme_font_size_override("font_size", 10)
	_minimap_poi_lbl.add_theme_color_override("font_color", Color(1.0, 0.95, 0.72))
	_minimap_poi_lbl.add_theme_color_override("font_outline_color", Color(0.0, 0.0, 0.0, 0.95))
	_minimap_poi_lbl.add_theme_constant_override("outline_size", 3)
	_minimap_poi_lbl.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_minimap_panel.add_child(_minimap_poi_lbl)

	for _i in range(30):
		var bd := ColorRect.new()
		bd.color = Color(1.0, 0.24, 0.20)
		bd.size = Vector2(5, 5)
		bd.visible = false
		bd.mouse_filter = Control.MOUSE_FILTER_IGNORE
		_minimap_panel.add_child(bd)
		_bot_dots.append(bd)

	_minimap_btn = Button.new()
	_minimap_btn.flat = true
	_minimap_btn.focus_mode = Control.FOCUS_NONE
	_minimap_btn.set_anchors_preset(Control.PRESET_FULL_RECT)
	_minimap_btn.pressed.connect(_toggle_map)
	_minimap_panel.add_child(_minimap_btn)

	var fly_btn := _make_btn("FLY (V)", Vector2(80, 32), Color(0.12, 0.16, 0.22, 0.80), Color(0.45, 0.72, 0.95), func():
		if _player: _player.toggle_fly_mode()
	, 11, 8)
	fly_btn.set_anchors_preset(Control.PRESET_TOP_RIGHT)
	fly_btn.offset_left = -94
	fly_btn.offset_top = 186
	fly_btn.offset_right = -14
	fly_btn.offset_bottom = 218
	add_child(fly_btn)

	var lobby_btn := _make_btn("LOBBY", Vector2(80, 30), Color(0.16, 0.12, 0.05, 0.88), Color(0.96, 0.74, 0.20), func():
		Input.set_mouse_mode(Input.MOUSE_MODE_VISIBLE)
		get_tree().change_scene_to_file("res://scenes/lobby.tscn")
	, 11, 8)
	lobby_btn.set_anchors_preset(Control.PRESET_TOP_RIGHT)
	lobby_btn.offset_left = -94
	lobby_btn.offset_top = 224
	lobby_btn.offset_right = -14
	lobby_btn.offset_bottom = 254
	add_child(lobby_btn)

	# 4. Center Crosshair (clean 4-tick reticle)
	_crosshair = Control.new()
	_crosshair.set_anchors_preset(Control.PRESET_CENTER)
	_crosshair.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(_crosshair)
	for tick_rect in [
		Rect2(-11, -1, 7, 2),
		Rect2(4, -1, 7, 2),
		Rect2(-1, -11, 2, 7),
		Rect2(-1, 4, 2, 7),
		Rect2(-1.5, -1.5, 3, 3),
	]:
		var cr := ColorRect.new()
		cr.color = Color(1.0, 0.95, 0.45, 0.9)
		cr.position = tick_rect.position
		cr.size = tick_rect.size
		cr.mouse_filter = Control.MOUSE_FILTER_IGNORE
		_crosshair.add_child(cr)

	_hitmarker = Control.new()
	_hitmarker.set_anchors_preset(Control.PRESET_CENTER)
	_hitmarker.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_hitmarker.visible = false
	add_child(_hitmarker)
	for ang_deg in [45.0, 135.0]:
		var hm := ColorRect.new()
		hm.color = Color(1.0, 0.25, 0.20, 0.95)
		hm.size = Vector2(18, 2)
		hm.position = Vector2(-9, -1)
		hm.pivot_offset = Vector2(9, 1)
		hm.rotation_degrees = ang_deg
		hm.mouse_filter = Control.MOUSE_FILTER_IGNORE
		_hitmarker.add_child(hm)

	# 5. Center-Top Toast & Cast Progress Bar
	_toast_label = Label.new()
	_toast_label.set_anchors_preset(Control.PRESET_CENTER)
	_toast_label.offset_left = -160
	_toast_label.offset_right = 160
	_toast_label.offset_top = -140
	_toast_label.offset_bottom = -112
	_toast_label.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	_toast_label.add_theme_font_size_override("font_size", 15)
	_toast_label.add_theme_color_override("font_color", Color(1.0, 0.92, 0.35))
	_toast_label.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(_toast_label)

	_cast_panel = PanelContainer.new()
	_cast_panel.set_anchors_preset(Control.PRESET_CENTER)
	_cast_panel.offset_left = -120
	_cast_panel.offset_right = 120
	_cast_panel.offset_top = 68
	_cast_panel.offset_bottom = 104
	_cast_panel.visible = false
	_cast_panel.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_cast_panel.add_theme_stylebox_override("panel", _make_round_style(Color(0.06, 0.08, 0.11, 0.85), Color(0.25, 0.88, 0.55), 1, 8))
	add_child(_cast_panel)

	var cast_vb := VBoxContainer.new()
	_cast_panel.add_child(cast_vb)
	_cast_lbl = Label.new()
	_cast_lbl.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	_cast_lbl.add_theme_font_size_override("font_size", 12)
	cast_vb.add_child(_cast_lbl)
	_cast_bar = ProgressBar.new()
	_cast_bar.show_percentage = false
	_cast_bar.custom_minimum_size = Vector2(220, 10)
	cast_vb.add_child(_cast_bar)

	# 6. Left-Side Dynamic Floating Joystick + Sprint Lock
	_joy_ring = Panel.new()
	_joy_ring.size = Vector2(_joy_radius * 2.0, _joy_radius * 2.0)
	_joy_ring.set_anchors_preset(Control.PRESET_BOTTOM_LEFT)
	_joy_ring.offset_left = 82
	_joy_ring.offset_top = -238
	_joy_ring.offset_right = 82 + _joy_radius * 2.0
	_joy_ring.offset_bottom = -238 + _joy_radius * 2.0
	_joy_ring.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_joy_ring.add_theme_stylebox_override("panel", _make_round_style(Color(0.08, 0.10, 0.14, 0.36), Color(1, 1, 1, 0.42), 2, 999))
	add_child(_joy_ring)

	_joy_knob = Panel.new()
	_joy_knob.size = Vector2(52, 52)
	_joy_knob.position = Vector2(_joy_radius - 26, _joy_radius - 26)
	_joy_knob.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_joy_knob.add_theme_stylebox_override("panel", _make_round_style(Color(0.98, 0.82, 0.25, 0.82), Color.WHITE, 2, 999))
	_joy_ring.add_child(_joy_knob)

	_sprint_lock_pill = PanelContainer.new()
	_sprint_lock_pill.size = Vector2(88, 22)
	_sprint_lock_pill.position = Vector2(_joy_radius - 44, -30)
	_sprint_lock_pill.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_sprint_lock_pill.add_theme_stylebox_override("panel", _make_round_style(Color(0.08, 0.10, 0.14, 0.72), Color(0.6, 0.7, 0.8, 0.6), 1, 8))
	_joy_ring.add_child(_sprint_lock_pill)
	_sprint_lock_lbl = Label.new()
	_sprint_lock_lbl.text = "SPRINT LOCK"
	_sprint_lock_lbl.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	_sprint_lock_lbl.add_theme_font_size_override("font_size", 10)
	_sprint_lock_pill.add_child(_sprint_lock_lbl)

	# Left-side Fire, Run, Grenade, Wall utilities (Free Fire ergonomic left thumb cluster)
	_left_combat_group = Control.new()
	_left_combat_group.set_anchors_preset(Control.PRESET_BOTTOM_LEFT)
	_left_combat_group.offset_left = 14
	_left_combat_group.offset_top = -360
	_left_combat_group.offset_right = 270
	_left_combat_group.offset_bottom = -14
	_left_combat_group.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(_left_combat_group)

	var left_fire := _make_btn("FIRE", Vector2(62, 62), Color(0.82, 0.24, 0.16, 0.82), Color(1.0, 0.68, 0.35), func(): pass, 13, 999)
	_wire_hold_fire_btn(left_fire)
	left_fire.position = Vector2(10, 42)
	_left_combat_group.add_child(left_fire)

	_sprint_btn = _make_btn("RUN", Vector2(72, 40), Color(0.12, 0.16, 0.22, 0.85), Color(0.45, 0.72, 0.95), func(): pass, 13, 12)
	_sprint_btn.button_down.connect(func():
		if _player: _player.toggle_sprint()
	)
	_sprint_btn.position = Vector2(82, 32)
	_left_combat_group.add_child(_sprint_btn)

	_grenade_btn = _make_btn("FRAG (G)\nx3", Vector2(72, 46), Color(0.14, 0.24, 0.14, 0.86), Color(0.45, 0.85, 0.38), func():
		if _player: _player.throw_grenade()
	, 11, 10)
	_grenade_btn.position = Vector2(10, 272)
	_left_combat_group.add_child(_grenade_btn)

	_wall_btn = _make_btn("WALL (Q)\nx3", Vector2(72, 46), Color(0.08, 0.24, 0.32, 0.86), Color(0.25, 0.86, 0.96), func():
		if _player: _player.deploy_gloo_wall()
	, 11, 10)
	_wall_btn.position = Vector2(92, 272)
	_left_combat_group.add_child(_wall_btn)

	# 7. Bottom-Center Survival Bars + Medkit / Drink + Weapon Loadout Cards (raised above Android nav bar)
	var bot_center := VBoxContainer.new()
	bot_center.set_anchors_preset(Control.PRESET_CENTER_BOTTOM)
	bot_center.offset_left = -225
	bot_center.offset_right = 225
	bot_center.offset_top = -172
	bot_center.offset_bottom = -32
	bot_center.add_theme_constant_override("separation", 5)
	add_child(bot_center)

	# Healing & Reload row
	var util_row := HBoxContainer.new()
	util_row.alignment = BoxContainer.ALIGNMENT_CENTER
	util_row.add_theme_constant_override("separation", 8)
	bot_center.add_child(util_row)

	_medkit_btn = _make_btn("MEDKIT (4) x2", Vector2(118, 34), Color(0.32, 0.10, 0.12, 0.88), Color(0.95, 0.32, 0.32), func():
		if _player: _player.use_medkit()
	, 11, 8)
	util_row.add_child(_medkit_btn)

	_drink_btn = _make_btn("DRINK (5) x3", Vector2(112, 34), Color(0.08, 0.22, 0.34, 0.88), Color(0.28, 0.78, 1.0), func():
		if _player: _player.use_drink()
	, 11, 8)
	util_row.add_child(_drink_btn)

	_reload_btn = _make_btn("RELOAD (R)", Vector2(94, 34), Color(0.16, 0.18, 0.22, 0.88), Color(0.85, 0.78, 0.42), func():
		if _player: _player.reload_pistol()
	, 11, 8)
	util_row.add_child(_reload_btn)

	# EP + HP bars
	_ep_bar = ProgressBar.new()
	_ep_bar.show_percentage = false
	_ep_bar.custom_minimum_size = Vector2(420, 6)
	_ep_bar.add_theme_stylebox_override("background", _make_round_style(Color(0.08, 0.08, 0.10, 0.8), Color.TRANSPARENT, 0, 3))
	_ep_bar.add_theme_stylebox_override("fill", _make_round_style(Color(0.98, 0.66, 0.16), Color.TRANSPARENT, 0, 3))
	bot_center.add_child(_ep_bar)

	var hp_wrap := Control.new()
	hp_wrap.custom_minimum_size = Vector2(420, 20)
	bot_center.add_child(hp_wrap)

	_hp_bar = ProgressBar.new()
	_hp_bar.show_percentage = false
	_hp_bar.set_anchors_preset(Control.PRESET_FULL_RECT)
	_hp_bar.add_theme_stylebox_override("background", _make_round_style(Color(0.08, 0.10, 0.12, 0.85), Color(0.5, 0.6, 0.65, 0.7), 1, 5))
	_hp_bar.add_theme_stylebox_override("fill", _make_round_style(Color(0.22, 0.82, 0.42), Color.TRANSPARENT, 0, 5))
	hp_wrap.add_child(_hp_bar)

	_hp_lbl = Label.new()
	_hp_lbl.set_anchors_preset(Control.PRESET_FULL_RECT)
	_hp_lbl.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	_hp_lbl.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	_hp_lbl.add_theme_font_size_override("font_size", 12)
	hp_wrap.add_child(_hp_lbl)

	# Weapon Loadout Cards
	var w_row := HBoxContainer.new()
	w_row.alignment = BoxContainer.ALIGNMENT_CENTER
	w_row.add_theme_constant_override("separation", 6)
	bot_center.add_child(w_row)

	_slot_fist_btn = _make_btn("[1] FIST\nUnarmed", Vector2(96, 48), Color(0.10, 0.12, 0.16, 0.86), Color(0.55, 0.62, 0.72), func():
		if _player: _player.equip_weapon("unarmed")
	, 11, 8)
	w_row.add_child(_slot_fist_btn)

	_slot_pistol_btn = _make_btn("[2] DEAGLE\n12 / 48", Vector2(118, 48), Color(0.10, 0.12, 0.16, 0.86), Color(0.55, 0.62, 0.72), func():
		if _player: _player.equip_weapon("pistol")
	, 11, 8)
	w_row.add_child(_slot_pistol_btn)

	_slot_m4_btn = _make_btn("[3] M4A1\n30 / 90", Vector2(118, 48), Color(0.10, 0.12, 0.16, 0.86), Color(0.55, 0.62, 0.72), func():
		if _player: _player.equip_weapon("m4")
	, 11, 8)
	w_row.add_child(_slot_m4_btn)

	_slot_katana_btn = _make_btn("[4] KATANA\nMelee", Vector2(96, 48), Color(0.10, 0.12, 0.16, 0.86), Color(0.55, 0.62, 0.72), func():
		if _player: _player.equip_weapon("katana")
	, 11, 8)
	w_row.add_child(_slot_katana_btn)

	# 8. Right-Side Free Fire / PUBG Ergonomic Combat & Stance Arc
	_combat_group = Control.new()
	_combat_group.set_anchors_preset(Control.PRESET_BOTTOM_RIGHT)
	_combat_group.offset_left = -310
	_combat_group.offset_top = -310
	_combat_group.offset_right = -12
	_combat_group.offset_bottom = -12
	_combat_group.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(_combat_group)

	var main_fire := _make_btn("FIRE", Vector2(92, 92), Color(0.86, 0.24, 0.16, 0.88), Color(1.0, 0.78, 0.35), func(): pass, 16, 999)
	_wire_hold_fire_btn(main_fire)
	main_fire.position = Vector2(102, 118)
	_combat_group.add_child(main_fire)

	var em_btn := _make_btn("EMOTE", Vector2(64, 48), Color(0.24, 0.12, 0.36, 0.88), Color(0.84, 0.45, 1.0), func():
		if _player and _player.has_method("trigger_emote"): _player.trigger_emote()
	, 11, 999)
	em_btn.position = Vector2(36, 134)
	_combat_group.add_child(em_btn)

	_scope_btn = _make_btn("SCOPE\n(B)", Vector2(64, 64), Color(0.10, 0.15, 0.22, 0.84), Color(0.45, 0.78, 0.95), func():
		if _player: _player.toggle_ads()
	, 11, 999)
	_scope_btn.position = Vector2(36, 54)
	_combat_group.add_child(_scope_btn)

	var jump_btn := _make_btn("JUMP", Vector2(64, 64), Color(0.12, 0.16, 0.22, 0.84), Color(0.75, 0.82, 0.90), func():
		if _player: _player.trigger_jump()
	, 12, 999)
	jump_btn.position = Vector2(214, 46)
	_combat_group.add_child(jump_btn)

	_crouch_btn = _make_btn("CROUCH\n(C)", Vector2(64, 64), Color(0.12, 0.16, 0.22, 0.84), Color(0.75, 0.82, 0.90), func():
		if _player: _player.toggle_crouch()
	, 11, 999)
	_crouch_btn.position = Vector2(218, 134)
	_combat_group.add_child(_crouch_btn)

	_prone_btn = _make_btn("PRONE\n(Z)", Vector2(64, 64), Color(0.12, 0.16, 0.22, 0.84), Color(0.75, 0.82, 0.90), func():
		if _player: _player.toggle_prone()
	, 11, 999)
	_prone_btn.position = Vector2(192, 218)
	_combat_group.add_child(_prone_btn)

	# 9. Context Action Buttons: PICKUP + DRIVE/EXIT CAR
	_pickup_btn = _make_btn("PICKUP (E)", Vector2(170, 46), Color(0.32, 0.24, 0.06, 0.92), Color(1.0, 0.84, 0.24), func():
		if _player: _player.pickup_nearest_loot()
	, 13, 10)
	_pickup_btn.set_anchors_preset(Control.PRESET_CENTER_RIGHT)
	_pickup_btn.offset_left = -210
	_pickup_btn.offset_right = -40
	_pickup_btn.offset_top = -54
	_pickup_btn.offset_bottom = -8
	_pickup_btn.visible = false
	add_child(_pickup_btn)

	_car_btn = _make_btn("DRIVE CAR (E)", Vector2(170, 46), Color(0.08, 0.24, 0.36, 0.92), Color(0.35, 0.85, 1.0), func():
		if _player: _player.try_toggle_car()
	, 13, 10)
	_car_btn.set_anchors_preset(Control.PRESET_CENTER_RIGHT)
	_car_btn.offset_left = -210
	_car_btn.offset_right = -40
	_car_btn.offset_top = 4
	_car_btn.offset_bottom = 50
	_car_btn.visible = false
	add_child(_car_btn)

	# 10. Airdrop Plane / Skydive / Parachute Controls (100% English)
	_drop_btn = _make_btn("JUMP FROM PLANE", Vector2(240, 52), Color(0.88, 0.44, 0.06, 0.94), Color(1.0, 0.86, 0.30), func():
		if not _player:
			return
		var dp := str(_player.get("drop_phase"))
		if dp == "plane":
			_player.jump_from_plane()
		elif dp == "skydive":
			_player.open_parachute()
	, 15, 14)
	_drop_btn.set_anchors_preset(Control.PRESET_CENTER_BOTTOM)
	_drop_btn.offset_left = -120
	_drop_btn.offset_right = 120
	_drop_btn.offset_top = -238
	_drop_btn.offset_bottom = -186
	_drop_btn.visible = false
	add_child(_drop_btn)

	_drop_alt_lbl = Label.new()
	_drop_alt_lbl.set_anchors_preset(Control.PRESET_CENTER_BOTTOM)
	_drop_alt_lbl.offset_left = -150
	_drop_alt_lbl.offset_right = 150
	_drop_alt_lbl.offset_top = -270
	_drop_alt_lbl.offset_bottom = -242
	_drop_alt_lbl.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	_drop_alt_lbl.add_theme_font_size_override("font_size", 14)
	_drop_alt_lbl.add_theme_color_override("font_color", Color(0.55, 0.95, 1.0))
	_drop_alt_lbl.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_drop_alt_lbl.visible = false
	add_child(_drop_alt_lbl)


func _toggle_map() -> void:
	_map_expanded = not _map_expanded
	if _map_expanded:
		_minimap_panel.set_anchors_preset(Control.PRESET_CENTER)
		_minimap_panel.offset_left = -300
		_minimap_panel.offset_top = -300
		_minimap_panel.offset_right = 300
		_minimap_panel.offset_bottom = 300
	else:
		_minimap_panel.set_anchors_preset(Control.PRESET_TOP_RIGHT)
		_minimap_panel.offset_left = -182
		_minimap_panel.offset_top = 12
		_minimap_panel.offset_right = -14
		_minimap_panel.offset_bottom = 180


func _unhandled_input(event: InputEvent) -> void:
	if event.is_action_pressed("toggle_map"):
		_toggle_map()

	if event is InputEventScreenTouch:
		var vp_size := get_viewport().get_visible_rect().size
		if event.pressed:
			if _joy_ring.visible and event.position.x < vp_size.x * 0.45 and _joy_touch_id == -1:
				_joy_touch_id = event.index
				# Dynamic floating joystick centers on touch inside lower-left pad
				_joy_default_center = Vector2(150.0, vp_size.y - 170.0)
				_joy_center = event.position.clamp(Vector2(85.0, vp_size.y * 0.45), Vector2(vp_size.x * 0.38, vp_size.y - 80.0))
				_joy_ring.position = _joy_center - Vector2(_joy_radius, _joy_radius)
				_update_joystick(event.position)
			elif _look_touch_id == -1:
				_look_touch_id = event.index
		else:
			if event.index == _joy_touch_id:
				_joy_touch_id = -1
				_joy_ring.position = Vector2(82.0, vp_size.y - 238.0)
				_joy_knob.position = Vector2(_joy_radius - 26, _joy_radius - 26)
				if _player:
					if _player.touch_sprint_lock:
						_player.auto_sprint = true
					_player.touch_move_vec = Vector2.ZERO
					_player.touch_sprint_lock = false
			elif event.index == _look_touch_id:
				_look_touch_id = -1

	elif event is InputEventScreenDrag:
		if event.index == _joy_touch_id:
			_update_joystick(event.position)
		elif event.index == _look_touch_id and _player:
			if _player.is_driving and _player.active_car:
				_player.active_car.add_touch_look(event.relative)
			else:
				_player.add_touch_look(event.relative)


func _update_joystick(touch_pos: Vector2) -> void:
	var delta_v := touch_pos - _joy_center
	var sprint_locked := delta_v.y < -_joy_radius * 0.90 and absf(delta_v.x) < _joy_radius * 0.90
	var clamped := delta_v
	if clamped.length() > _joy_radius:
		clamped = clamped.normalized() * _joy_radius
	_joy_knob.position = Vector2(_joy_radius - 26, _joy_radius - 26) + clamped
	if _player:
		_player.touch_move_vec = clamped / _joy_radius
		_player.touch_sprint_lock = sprint_locked
		if delta_v.y > _joy_radius * 0.35:
			_player.auto_sprint = false


func _set_btn_active(btn: Button, active: bool, active_col: Color, idle_col: Color, radius: int = 10) -> void:
	if not btn:
		return
	var col := active_col if active else idle_col
	btn.add_theme_stylebox_override("normal", _make_round_style(Color(col.r * 0.32, col.g * 0.32, col.b * 0.32, 0.88), col, 2, radius))


func _heading_text(cam_fwd: Vector3) -> String:
	var deg := int(round(fposmod(rad_to_deg(atan2(cam_fwd.x, -cam_fwd.z)), 360.0)))
	var dirs := ["N", "NE", "E", "SE", "S", "SW", "W", "NW"]
	var cardinal: String = dirs[int(round(deg / 45.0)) % 8]
	return "<  %s  |  %03d deg  >" % [cardinal, deg]


func _process(delta: float) -> void:
	if not _player:
		return
	var p := _player.global_position
	var cam := get_viewport().get_camera_3d()
	if cam and _compass_label:
		_compass_label.text = _heading_text(-cam.global_transform.basis.z)

	if _crosshair and _crosshair.visible:
		var has_tgt := bool(_player.get("enemy_in_crosshair"))
		var ch_col := Color(1.0, 0.20, 0.18, 0.96) if has_tgt else Color(1.0, 0.95, 0.45, 0.90)
		for child in _crosshair.get_children():
			if child is ColorRect:
				(child as ColorRect).color = ch_col
		_crosshair.scale = Vector2.ONE * (0.68 if _player.is_ads else 1.0)
	if _hitmarker:
		_hitmarker.visible = float(_player.get("hitmarker_timer")) > 0.0
	if _dmg_flash:
		var df := float(_player.get("damage_flash_timer"))
		_dmg_flash.color = Color(0.88, 0.08, 0.08, clampf(df * 1.1, 0.0, 0.36))

	# Cast / Reload bar stays smooth every frame
	_toast_label.text = _player.status_toast
	if _player.heal_action != "" and _player.heal_duration > 0.0:
		_cast_panel.visible = true
		_cast_lbl.text = "Applying Medkit... %.1fs" % _player.heal_timer if _player.heal_action == "medkit" else "Drinking Energy Drink... %.1fs" % _player.heal_timer
		_cast_bar.value = 100.0 * (1.0 - _player.heal_timer / _player.heal_duration)
	elif _player.reload_timer > 0.0:
		_cast_panel.visible = true
		var r_dur := 1.45 if _player.equipped_weapon == "m4" else 1.3
		var r_name := "Primary" if _player.equipped_weapon == "m4" else "Sidearm"
		var r_gs := get_node_or_null("/root/GameState")
		if r_gs:
			var rg := str(_player.get("_primary_gun_id")) if _player.equipped_weapon == "m4" else str(_player.get("_pistol_gun_id"))
			if rg in r_gs.WEAPONS:
				r_name = str(r_gs.WEAPONS[rg]["name"])
		_cast_lbl.text = "Reloading %s... %.1fs" % [r_name, _player.reload_timer]
		_cast_bar.value = 100.0 * (1.0 - _player.reload_timer / r_dur)
	else:
		_cast_panel.visible = false

	# Throttle heavy proximity scans, StyleBox updates, and minimap radar to 10 Hz for mobile FPS
	_hud_slow_timer -= delta
	if _hud_slow_timer > 0.0:
		return
	_hud_slow_timer = 0.10

	var drop_phase := str(_player.get("drop_phase"))
	var alt_agl := maxi(0, int(round(p.y - TerrainData.get_height(p.x, p.z))))

	var mode_str := "ON FOOT"
	var extra := ""
	if drop_phase == "plane":
		mode_str = "IN PLANE"
		extra = " | ALT %dm" % alt_agl
		_crosshair.visible = false
		_combat_group.visible = false
		_left_combat_group.visible = false
		_joy_ring.visible = false
		_car_btn.visible = false
		_drop_btn.visible = true
		_drop_btn.text = "JUMP FROM PLANE"
		_drop_alt_lbl.visible = true
		_drop_alt_lbl.text = "C-130 AIRDROP | ALT %dm — SELECT DROP ZONE" % alt_agl
	elif drop_phase == "skydive":
		mode_str = "SKYDIVE"
		extra = " | ALT %dm" % alt_agl
		_crosshair.visible = false
		_combat_group.visible = false
		_left_combat_group.visible = false
		_joy_ring.visible = true
		_car_btn.visible = false
		_drop_btn.visible = true
		_drop_btn.text = "OPEN PARACHUTE"
		_drop_alt_lbl.visible = true
		_drop_alt_lbl.text = "FREEFALL | ALT %dm (AUTO-CHUTE AT 68m)" % alt_agl
	elif drop_phase == "parachute":
		mode_str = "PARACHUTE"
		extra = " | ALT %dm" % alt_agl
		_crosshair.visible = false
		_combat_group.visible = false
		_left_combat_group.visible = false
		_joy_ring.visible = true
		_car_btn.visible = false
		_drop_btn.visible = false
		_drop_alt_lbl.visible = true
		_drop_alt_lbl.text = "PARACHUTE GLIDING | ALT %dm" % alt_agl
	elif _player.is_driving and _player.active_car:
		mode_str = "VEHICLE"
		extra = " | %d km/h" % _player.active_car.get_speed_kmh()
		_crosshair.visible = false
		_combat_group.visible = false
		_left_combat_group.visible = false
		_joy_ring.visible = true
		_car_btn.visible = true
		_car_btn.text = "EXIT CAR (E)"
		_drop_btn.visible = false
		_drop_alt_lbl.visible = false
	elif _player.is_flying:
		mode_str = "FREE-FLY"
		_crosshair.visible = true
		_combat_group.visible = true
		_left_combat_group.visible = true
		_joy_ring.visible = true
		_drop_btn.visible = false
		_drop_alt_lbl.visible = false
	else:
		_crosshair.visible = true
		_combat_group.visible = true
		_left_combat_group.visible = true
		_joy_ring.visible = true
		_drop_btn.visible = false
		_drop_alt_lbl.visible = false
		var near_car = _player.get_nearest_car()
		_car_btn.visible = (near_car != null)
		if near_car:
			_car_btn.text = "DRIVE CAR (E)"

	var stance_str: String = _player.stance.to_upper()
	_status_label.text = "%s | %s | POS (%.0f, %.0f, %.0f)%s" % [mode_str, stance_str, p.x, p.y, p.z, extra]

	var bots := get_tree().get_nodes_in_group("bots")
	var alive_bots: Array = []
	var active_bots: int = 0
	for b in bots:
		if b is Node3D and not bool(b.get("is_dead")):
			alive_bots.append(b)
			if not bool(b.get("is_hibernating")):
				active_bots += 1
	if _alive_label:
		_alive_label.text = "NEARBY %d | ALIVE %d | KILLS %d" % [active_bots, alive_bots.size() + 1, int(_player.get("kills"))]

	# HP / EP & Consumables
	_hp_bar.value = _player.hp
	_ep_bar.value = _player.ep
	_hp_lbl.text = "HP %d / %d  |  EP %d" % [int(round(_player.hp)), int(_player.max_hp), int(round(_player.ep))]
	_medkit_btn.text = "MEDKIT (4) x%d" % _player.medkit_count
	_drink_btn.text = "DRINK (5) x%d" % _player.drink_count
	_grenade_btn.text = "FRAG (G)\nx%d" % _player.grenade_count
	_wall_btn.text = "WALL (Q)\nx%d" % _player.gloo_wall_count

	# Weapon Cards
	var gs := get_node_or_null("/root/GameState")
	var sgun_name := "DEAGLE"
	var pgun_name := "AKM"
	var mgun_name := "KATANA"
	if gs and _player:
		var sg := str(_player.get("_pistol_gun_id"))
		var pg := str(_player.get("_primary_gun_id"))
		var mg := str(_player.get("_melee_gun_id"))
		if sg in gs.WEAPONS: sgun_name = str(gs.WEAPONS[sg]["name"]).to_upper()
		if pg in gs.WEAPONS: pgun_name = str(gs.WEAPONS[pg]["name"]).split(" ")[0].to_upper()
		if mg in gs.WEAPONS: mgun_name = "PAN" if mg == "pan" else "KATANA"
	_slot_pistol_btn.text = "[2] %s\n%d / %d" % [sgun_name, _player.ammo_mag, _player.ammo_reserve]
	if _slot_m4_btn:
		_slot_m4_btn.text = "[3] %s\n%d / %d" % [pgun_name, int(_player.get("m4_mag")), int(_player.get("m4_reserve"))]
	if _slot_katana_btn:
		_slot_katana_btn.text = "[4] %s\nMelee" % mgun_name
	var w_active := Color(1.0, 0.82, 0.25)
	var w_idle := Color(0.50, 0.58, 0.68)
	_set_btn_active(_slot_fist_btn, _player.equipped_weapon == "unarmed", w_active, w_idle)
	_set_btn_active(_slot_pistol_btn, _player.equipped_weapon == "pistol", w_active, w_idle)
	if _slot_m4_btn:
		_set_btn_active(_slot_m4_btn, _player.equipped_weapon == "m4", w_active, w_idle)
	_set_btn_active(_slot_katana_btn, _player.equipped_weapon == "katana", w_active, w_idle)

	# Stance, Scope & Sprint highlights
	_set_btn_active(_crouch_btn, _player.stance == "crouch", Color(0.35, 0.90, 0.55), Color(0.75, 0.82, 0.90), 999)
	_set_btn_active(_prone_btn, _player.stance == "prone", Color(0.35, 0.90, 0.55), Color(0.75, 0.82, 0.90), 999)
	_set_btn_active(_scope_btn, _player.is_ads, Color(0.28, 0.86, 1.0), Color(0.45, 0.78, 0.95), 999)
	var sprint_on: bool = bool(_player.get("auto_sprint")) or bool(_player.get("touch_sprint")) or bool(_player.get("touch_sprint_lock"))
	_set_btn_active(_sprint_btn, sprint_on, Color(1.0, 0.68, 0.18), Color(0.45, 0.72, 0.95), 12)
	_sprint_lock_lbl.add_theme_color_override("font_color", Color(1.0, 0.72, 0.20) if sprint_on else Color(0.82, 0.86, 0.92))

	# Nearby Loot Pickup Prompt
	var loot = null if _player.is_driving else _player.get_nearest_loot()
	if loot:
		_pickup_btn.visible = true
		_pickup_btn.text = "PICKUP: %s (E)" % str(loot.get_meta("loot_label", "Item")).to_upper()
	else:
		_pickup_btn.visible = false

	# Update zoomed local minimap in corner (2.5x zoom for wider POI/road clarity) or full island when expanded
	var u := clampf((p.x + 1024.0) / 2048.0, 0.0, 1.0)
	var v := clampf((p.z + 1024.0) / 2048.0, 0.0, 1.0)
	var m_size := _minimap_panel.size
	var zoom := 1.0 if _map_expanded else 2.5
	var tex_size := m_size * zoom
	_minimap_tex_rect.size = tex_size
	if _map_expanded:
		_minimap_tex_rect.position = Vector2.ZERO
	else:
		var ox := clampf(m_size.x * 0.5 - u * tex_size.x, m_size.x - tex_size.x, 0.0)
		var oy := clampf(m_size.y * 0.5 - v * tex_size.y, m_size.y - tex_size.y, 0.0)
		_minimap_tex_rect.position = Vector2(ox, oy)
	var p_center := _minimap_tex_rect.position + Vector2(u * tex_size.x, v * tex_size.y)
	_player_dot.position = p_center - Vector2(3.0, 3.0)
	if is_instance_valid(_player_arrow):
		_player_arrow.position = p_center
		_player_arrow.rotation = -float(_player.get("_yaw"))

	var nearest_poi := "Verdant Ridge"
	var nearest_d := 1e9
	for pi in range(POIS.size()):
		var pinfo: Dictionary = POIS[pi]
		var wp: Vector3 = pinfo["pos"]
		var d2 := Vector2(p.x - wp.x, p.z - wp.z).length()
		if d2 < nearest_d:
			nearest_d = d2
			nearest_poi = str(pinfo["name"])
		if pi < _poi_dots.size():
			var pu := clampf((wp.x + 1024.0) / 2048.0, 0.0, 1.0)
			var pv := clampf((wp.z + 1024.0) / 2048.0, 0.0, 1.0)
			var pp := _minimap_tex_rect.position + Vector2(pu * tex_size.x - 3.0, pv * tex_size.y - 3.0)
			_poi_dots[pi].position = pp
			_poi_dots[pi].visible = (pp.x >= 0.0 and pp.y >= 0.0 and pp.x <= m_size.x - 6.0 and pp.y <= m_size.y - 6.0)
	if is_instance_valid(_minimap_poi_lbl):
		_minimap_poi_lbl.text = nearest_poi.to_upper()

	# Enemy radar dots on Minimap
	var dot_i := 0
	for b in alive_bots:
		if dot_i >= _bot_dots.size():
			break
		var bp := (b as Node3D).global_position
		if not _map_expanded and bp.distance_to(p) > 260.0:
			continue
		var bu := clampf((bp.x + 1024.0) / 2048.0, 0.0, 1.0)
		var bv := clampf((bp.z + 1024.0) / 2048.0, 0.0, 1.0)
		var dp := _minimap_tex_rect.position + Vector2(bu * tex_size.x - 2.5, bv * tex_size.y - 2.5)
		if dp.x >= 0.0 and dp.y >= 0.0 and dp.x <= m_size.x - 5.0 and dp.y <= m_size.y - 5.0:
			var drect := _bot_dots[dot_i]
			var cat := str(b.get("category"))
			drect.color = Color(0.32, 1.0, 0.45) if cat == "alien" else (Color(1.0, 0.72, 0.18) if cat == "animal" else Color(1.0, 0.24, 0.20))
			drect.position = dp
			drect.visible = true
			dot_i += 1
	while dot_i < _bot_dots.size():
		_bot_dots[dot_i].visible = false
		dot_i += 1
