class_name TerrainData
extends RefCounted
## Exact 257x257 heightmap lookup and native Godot HeightMapShape3D collider generator.

const RES := 257
const WORLD_SIZE := 2048.0
const HALF_WORLD := 1024.0
const CELL_SIZE := 8.0

static var _heights: PackedFloat32Array = PackedFloat32Array()
static var _loaded: bool = false


static func ensure_loaded() -> void:
	if _loaded:
		return
	var path := "res://assets/terrain_collision_257.f32"
	var f := FileAccess.open(path, FileAccess.READ)
	if f:
		var raw := f.get_buffer(RES * RES * 4)
		_heights = raw.to_float32_array()
		f.close()
		_loaded = _heights.size() == RES * RES
	else:
		push_error("Missing terrain collision file: " + path)


static func get_height(x: float, z: float) -> float:
	ensure_loaded()
	if not _loaded:
		return 0.0
	var u := clampf((x + HALF_WORLD) / WORLD_SIZE, 0.0, 1.0) * (RES - 1)
	var v := clampf((z + HALF_WORLD) / WORLD_SIZE, 0.0, 1.0) * (RES - 1)
	var x0 := mini(int(u), RES - 1)
	var z0 := mini(int(v), RES - 1)
	var x1 := mini(x0 + 1, RES - 1)
	var z1 := mini(z0 + 1, RES - 1)
	var fx := u - x0
	var fz := v - z0
	var h00 := _heights[z0 * RES + x0]
	var h10 := _heights[z0 * RES + x1]
	var h01 := _heights[z1 * RES + x0]
	var h11 := _heights[z1 * RES + x1]
	return lerpf(lerpf(h00, h10, fx), lerpf(h01, h11, fx), fz)


static func create_terrain_collider() -> StaticBody3D:
	ensure_loaded()
	var body := StaticBody3D.new()
	body.name = "TerrainHeightCollider"
	body.collision_layer = 1
	body.collision_mask = 0
	if not _loaded:
		return body

	var shape := HeightMapShape3D.new()
	shape.map_width = RES
	shape.map_depth = RES
	shape.map_data = _heights

	var col := CollisionShape3D.new()
	col.shape = shape
	col.scale = Vector3(CELL_SIZE, 1.0, CELL_SIZE)
	body.add_child(col)
	return body
