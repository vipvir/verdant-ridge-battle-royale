extends Node3D
## Cinematic Sky, Dynamic HDR Clouds, Lighting, Sun Corona, Floating Dust Motes,
## and Reusable PBR VFX Helpers (Explosions, Fire/Smoke Plumes, Muzzle Sparks, Hit Sparks).

var _player: Node3D = null
var _cloud_mat: ShaderMaterial = null
var _motes: CPUParticles3D = null
var _time: float = 0.0


func _ready() -> void:
	var root := get_parent()
	_player = root.get_node_or_null("Player") as Node3D
	_upgrade_environment_and_sun(root)
	_create_cloud_dome()
	_create_ambient_dust_motes()


func _upgrade_environment_and_sun(root: Node) -> void:
	var we := root.get_node_or_null("WorldEnvironment") as WorldEnvironment
	if we:
		var sky_mat := ProceduralSkyMaterial.new()
		sky_mat.sky_top_color = Color(0.08, 0.24, 0.56)
		sky_mat.sky_horizon_color = Color(0.68, 0.78, 0.90)
		sky_mat.sky_curve = 0.14
		sky_mat.sky_energy_multiplier = 1.25
		sky_mat.ground_bottom_color = Color(0.07, 0.16, 0.24)
		sky_mat.ground_horizon_color = Color(0.54, 0.68, 0.80)
		sky_mat.sun_angle_max = 18.0
		sky_mat.sun_curve = 0.08

		var sky := Sky.new()
		sky.sky_material = sky_mat
		sky.radiance_size = Sky.RADIANCE_SIZE_64

		var env := Environment.new()
		env.background_mode = Environment.BG_SKY
		env.sky = sky
		env.ambient_light_source = Environment.AMBIENT_SOURCE_SKY
		env.ambient_light_sky_contribution = 0.45
		env.ambient_light_energy = 1.05
		env.reflected_light_source = Environment.REFLECTION_SOURCE_SKY

		# ACES Filmic HDR + Mobile-Fast Atmospheric Depth Fog (glow off to avoid full-screen blur passes on ES3)
		env.tonemap_mode = Environment.TONE_MAPPER_ACES
		env.tonemap_exposure = 1.04
		env.tonemap_white = 6.0

		env.glow_enabled = false

		env.fog_enabled = true
		env.fog_light_color = Color(0.72, 0.82, 0.92)
		env.fog_light_energy = 1.05
		env.fog_sun_scatter = 0.35
		env.fog_density = 0.00038
		env.fog_aerial_perspective = 0.35
		env.fog_sky_affect = 0.30

		we.environment = env

	var sun := root.get_node_or_null("DirectionalLight3D") as DirectionalLight3D
	if sun:
		sun.light_color = Color(1.0, 0.92, 0.78)
		sun.light_energy = 1.32
		sun.light_indirect_energy = 1.0
		sun.shadow_enabled = true
		sun.directional_shadow_mode = DirectionalLight3D.SHADOW_PARALLEL_2_SPLITS
		sun.directional_shadow_max_distance = 115.0
		sun.shadow_bias = 0.05


func _create_cloud_dome() -> void:
	# Multi-layered drifting FBM procedural clouds across sky dome
	var dome := MeshInstance3D.new()
	dome.name = "CloudDome"
	var sp := SphereMesh.new()
	sp.radius = 2900.0
	sp.height = 2900.0
	sp.radial_segments = 16
	sp.rings = 8
	dome.mesh = sp
	dome.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF

	var sh := Shader.new()
	sh.code = """
shader_type spatial;
render_mode unshaded, cull_front, depth_draw_never, blend_mix;

uniform float u_time = 0.0;
uniform vec3 u_sun_dir = vec3(0.45, 0.62, -0.64);

float hash(vec2 p) {
	return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453);
}

float noise(vec2 p) {
	vec2 i = floor(p);
	vec2 f = fract(p);
	f = f * f * (3.0 - 2.0 * f);
	float a = hash(i);
	float b = hash(i + vec2(1.0, 0.0));
	float c = hash(i + vec2(0.0, 1.0));
	float d = hash(i + vec2(1.0, 1.0));
	return mix(mix(a, b, f.x), mix(c, d, f.x), f.y);
}

float fbm(vec2 p) {
	float v = 0.0;
	float a = 0.55;
	for (int i = 0; i < 2; i++) {
		v += a * noise(p);
		p *= 2.15;
		a *= 0.45;
	}
	return v;
}

varying vec3 v_world_dir;

void vertex() {
	v_world_dir = normalize(VERTEX);
}

void fragment() {
	vec3 d = normalize(v_world_dir);
	float elev = d.y;
	if (elev < 0.03) {
		ALPHA = 0.0;
		ALBEDO = vec3(0.0);
	} else {
		vec2 uv = d.xz / (elev + 0.22);
		float n1 = fbm(uv * 0.85 + vec2(u_time * 0.008, u_time * 0.004));
		float n2 = fbm(uv * 1.90 - vec2(u_time * 0.012, 0.0));
		float density = smoothstep(0.46, 0.78, n1 * 0.72 + n2 * 0.35);
		float horizon_fade = smoothstep(0.03, 0.24, elev);
		float sun_dot = max(0.0, dot(d, normalize(u_sun_dir)));
		vec3 cloud_col = mix(vec3(0.76, 0.82, 0.90), vec3(1.0, 0.96, 0.88), clamp(density * 0.8 + pow(sun_dot, 3.0) * 0.65, 0.0, 1.0));
		// Subtle warm golden sun halo + disc in the sky
		float sun_halo = pow(sun_dot, 24.0) * 0.55 + smoothstep(0.996, 0.999, sun_dot) * 1.6;
		ALBEDO = cloud_col + vec3(1.0, 0.84, 0.55) * sun_halo;
		ALPHA = clamp(density * 0.76 * horizon_fade + sun_halo * 0.45, 0.0, 0.92);
	}
}
"""
	_cloud_mat = ShaderMaterial.new()
	_cloud_mat.shader = sh
	dome.material_override = _cloud_mat
	add_child(dome)


func _create_ambient_dust_motes() -> void:
	_motes = CPUParticles3D.new()
	_motes.name = "AmbientDustMotes"
	_motes.amount = 16
	_motes.lifetime = 5.5
	_motes.preprocess = 1.5
	_motes.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	_motes.emission_shape = CPUParticles3D.EMISSION_SHAPE_BOX
	_motes.emission_box_extents = Vector3(16.0, 7.0, 16.0)
	_motes.direction = Vector3(0.4, 0.2, 0.25)
	_motes.spread = 35.0
	_motes.initial_velocity_min = 0.4
	_motes.initial_velocity_max = 1.1
	_motes.gravity = Vector3(0.0, 0.08, 0.0)
	_motes.scale_amount_min = 0.6
	_motes.scale_amount_max = 1.2

	var qm := QuadMesh.new()
	qm.size = Vector2(0.08, 0.08)
	var mmat := StandardMaterial3D.new()
	mmat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	mmat.billboard_mode = BaseMaterial3D.BILLBOARD_ENABLED
	mmat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	mmat.albedo_color = Color(1.0, 0.92, 0.68, 0.48)
	qm.material = mmat
	_motes.mesh = qm
	add_child(_motes)


func _process(delta: float) -> void:
	_time += delta
	if _cloud_mat:
		_cloud_mat.set_shader_parameter("u_time", _time)
	if _player and _motes:
		_motes.global_position = _player.global_position + Vector3(0.0, 4.0, 0.0)


static func spawn_explosion_vfx(parent_node: Node, pos: Vector3, radius: float = 4.2) -> void:
	var root := Node3D.new()
	parent_node.add_child(root)
	root.global_position = pos

	# 1. Core bright HDR fireball sphere
	var fireball := MeshInstance3D.new()
	var sp := SphereMesh.new()
	sp.radius = radius * 0.55
	sp.height = radius * 1.1
	var fmat := StandardMaterial3D.new()
	fmat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	fmat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	fmat.albedo_color = Color(1.0, 0.58, 0.14, 0.85)
	fmat.emission_enabled = true
	fmat.emission = Color(1.0, 0.50, 0.10)
	fmat.emission_energy_multiplier = 3.5
	fireball.mesh = sp
	fireball.material_override = fmat
	root.add_child(fireball)

	# 2. Ground Shockwave Ring
	var ring := MeshInstance3D.new()
	var tm := TorusMesh.new()
	tm.inner_radius = 0.65
	tm.outer_radius = 1.05
	var rmat := StandardMaterial3D.new()
	rmat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	rmat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	rmat.albedo_color = Color(1.0, 0.72, 0.25, 0.78)
	ring.mesh = tm
	ring.material_override = rmat
	ring.position.y = 0.18
	root.add_child(ring)

	# 3. Mobile-fast CPUParticles3D Sparks
	var sparks := CPUParticles3D.new()
	sparks.one_shot = true
	sparks.explosiveness = 0.95
	sparks.amount = 18
	sparks.lifetime = 0.80
	sparks.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	sparks.direction = Vector3(0, 1, 0)
	sparks.spread = 75.0
	sparks.initial_velocity_min = 6.0
	sparks.initial_velocity_max = 15.0
	sparks.gravity = Vector3(0, -14.0, 0)
	var qm := BoxMesh.new()
	qm.size = Vector3(0.14, 0.14, 0.14)
	var smat := StandardMaterial3D.new()
	smat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	smat.albedo_color = Color(1.0, 0.65, 0.18)
	smat.emission_enabled = true
	smat.emission = Color(1.0, 0.50, 0.10)
	smat.emission_energy_multiplier = 2.2
	qm.material = smat
	sparks.mesh = qm
	sparks.emitting = true
	root.add_child(sparks)

	var light := OmniLight3D.new()
	light.light_color = Color(1.0, 0.58, 0.18)
	light.light_energy = 16.0
	light.omni_range = radius * 4.5
	root.add_child(light)

	var tw := parent_node.create_tween()
	tw.set_parallel(true)
	tw.tween_property(fireball, "scale", Vector3.ONE * 1.9, 0.35)
	tw.tween_property(fmat, "albedo_color:a", 0.0, 0.40)
	tw.tween_property(ring, "scale", Vector3(radius * 1.6, 1.0, radius * 1.6), 0.38)
	tw.tween_property(rmat, "albedo_color:a", 0.0, 0.38)
	tw.tween_property(light, "light_energy", 0.0, 0.45)

	parent_node.get_tree().create_timer(1.1).timeout.connect(root.queue_free)


static func create_fire_smoke_plume(parent_node: Node3D, local_pos: Vector3, intense_fire: bool = true) -> Node3D:
	var holder := Node3D.new()
	holder.position = local_pos
	parent_node.add_child(holder)

	# Dark rising engine/wreck smoke (CPUParticles3D for gl_compatibility mobile FPS)
	var smoke := CPUParticles3D.new()
	smoke.amount = 12
	smoke.lifetime = 1.8
	smoke.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	smoke.emission_shape = CPUParticles3D.EMISSION_SHAPE_SPHERE
	smoke.emission_sphere_radius = 0.45
	smoke.direction = Vector3(0.08, 1.0, 0.05)
	smoke.spread = 18.0
	smoke.initial_velocity_min = 2.0
	smoke.initial_velocity_max = 3.6
	smoke.gravity = Vector3(0, 0.6, 0)

	var sq := SphereMesh.new()
	sq.radius = 0.36
	sq.height = 0.72
	sq.radial_segments = 8
	sq.rings = 4
	var sq_mat := StandardMaterial3D.new()
	sq_mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	sq_mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	sq_mat.albedo_color = Color(0.14, 0.14, 0.15, 0.55)
	sq.material = sq_mat
	smoke.mesh = sq
	holder.add_child(smoke)

	if intense_fire:
		var fire := CPUParticles3D.new()
		fire.amount = 14
		fire.lifetime = 0.65
		fire.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		fire.emission_shape = CPUParticles3D.EMISSION_SHAPE_SPHERE
		fire.emission_sphere_radius = 0.42
		fire.direction = Vector3(0, 1, 0)
		fire.spread = 24.0
		fire.initial_velocity_min = 1.8
		fire.initial_velocity_max = 3.2
		fire.gravity = Vector3(0, 1.5, 0)

		var fq := SphereMesh.new()
		fq.radius = 0.26
		fq.height = 0.52
		fq.radial_segments = 8
		fq.rings = 4
		var fq_mat := StandardMaterial3D.new()
		fq_mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
		fq_mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
		fq_mat.albedo_color = Color(1.0, 0.42, 0.06, 0.85)
		fq_mat.emission_enabled = true
		fq_mat.emission = Color(1.0, 0.45, 0.08)
		fq_mat.emission_energy_multiplier = 2.4
		fq.material = fq_mat
		fire.mesh = fq
		holder.add_child(fire)

		var fl := OmniLight3D.new()
		fl.light_color = Color(1.0, 0.48, 0.12)
		fl.light_energy = 4.5
		fl.omni_range = 10.0
		fl.position = Vector3(0.0, 0.7, 0.0)
		holder.add_child(fl)

	return holder
