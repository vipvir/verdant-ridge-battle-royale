shader_type spatial;
render_mode blend_mix, depth_draw_opaque, cull_back;

uniform sampler2D albedo_tex : source_color, filter_linear_mipmap;
uniform bool use_remap = true;
uniform vec4 base_dark : source_color = vec4(0.11, 0.12, 0.15, 1.0);
uniform vec4 accent_col : source_color = vec4(0.92, 0.11, 0.16, 1.0);
uniform vec4 bright_col : source_color = vec4(0.93, 0.94, 0.96, 1.0);
uniform vec4 glow_col : source_color = vec4(1.0, 0.18, 0.22, 1.0);
uniform float glow_strength : hint_range(0.0, 3.0) = 0.85;
uniform float evo_speed : hint_range(0.0, 4.0) = 1.6;
uniform float preserve_white : hint_range(0.0, 1.0) = 1.0;

void fragment() {
	vec4 tex = texture(albedo_tex, UV);
	float lum = dot(tex.rgb, vec3(0.299, 0.587, 0.114));
	float sat = max(tex.r, max(tex.g, tex.b)) - min(tex.r, min(tex.g, tex.b));

	float slash1 = abs(fract(UV.x * 1.45 + UV.y * 1.05 - TIME * 0.08 * evo_speed) - 0.5);
	float slash_mask = smoothstep(0.065, 0.025, slash1);
	float vein_wave = 0.55 + 0.45 * sin(UV.y * 14.0 - TIME * 3.2 * evo_speed);

	vec3 final_col = tex.rgb;
	vec3 emis = vec3(0.0);

	if (use_remap) {
		float white_mask = smoothstep(0.60, 0.72, lum) * smoothstep(0.15, 0.04, sat) * preserve_white;
		vec3 dark_shade = base_dark.rgb * (0.35 + 0.85 * lum);
		vec3 acc_shade = accent_col.rgb * (0.55 + 0.55 * lum);
		final_col = mix(dark_shade, acc_shade, slash_mask);
		final_col = mix(final_col, bright_col.rgb * (0.75 + 0.30 * lum), white_mask);
		emis = glow_col.rgb * slash_mask * glow_strength * vein_wave;
	}

	float fresnel = pow(1.0 - clamp(dot(normalize(NORMAL), normalize(VIEW)), 0.0, 1.0), 3.0);
	ALBEDO = clamp(final_col, 0.0, 1.0);
	ROUGHNESS = mix(0.62, 0.32, slash_mask);
	METALLIC = mix(0.10, 0.35, slash_mask);
	EMISSION = emis + glow_col.rgb * fresnel * (0.12 * glow_strength);
}
