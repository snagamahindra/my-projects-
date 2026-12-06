shader_type spatial;
render_mode cull_disabled;
// Faceted low-poly character material: gradient along an axis, glow, rim light, optional smooth normals.
uniform vec3 col_a : source_color = vec3(0.5);
uniform vec3 col_b : source_color = vec3(0.8);
uniform vec3 emit_color : source_color = vec3(0.0);
uniform float emit_energy = 0.0;
uniform vec3 rim_color : source_color = vec3(0.7, 0.85, 1.0);
uniform float rim_energy = 0.45;
uniform vec3 grad_axis = vec3(0.0, 1.0, 0.0);
uniform float g0 = -0.5;
uniform float g1 = 0.5;
uniform float metal = 0.0;
uniform float rough = 0.55;
uniform bool smooth_n = false;
uniform vec3 tint : source_color = vec3(1.0);
uniform sampler2D albedo_tex : source_color, filter_linear_mipmap;
uniform bool use_tex = false;
uniform float tex_emit = 0.0;
uniform float tex_gain = 0.7;
uniform float flap_amp = 0.0;
uniform float flap_rest = 0.0;
uniform float flap_ph = 0.0;
uniform float flap_lag = 1.1;
uniform float body_w = 0.3;
varying float hh;

void vertex() {
	float fd = max(abs(VERTEX.x) - body_w, 0.0);
	if (flap_amp != 0.0 || flap_rest != 0.0) {
		float ang = flap_rest + flap_amp * sin(flap_ph - flap_lag * fd);
		VERTEX.y += fd * sin(ang);
		VERTEX.x -= sign(VERTEX.x) * fd * (1.0 - cos(ang));
	}
	hh = clamp((dot(VERTEX, grad_axis) - g0) / max(g1 - g0, 0.0001), 0.0, 1.0);
}

void fragment() {
	vec3 n = NORMAL;
	if (!smooth_n) {
		n = normalize(cross(dFdx(VERTEX), dFdy(VERTEX)));
	}
	if (dot(n, VIEW) < 0.0) {
		n = -n;
	}
	NORMAL = n;
	vec3 alb = mix(col_a, col_b, hh);
	vec3 tex_e = vec3(0.0);
	if (use_tex) {
		vec4 tc = texture(albedo_tex, UV);
		if (tc.a < 0.35) {
			discard;
		}
		alb = tc.rgb * tex_gain;
		tex_e = tc.rgb * tex_emit;
	}
	ALBEDO = alb * tint;
	float rim = pow(1.0 - clamp(dot(n, VIEW), 0.0, 1.0), 2.5);
	EMISSION = (emit_color * emit_energy + rim_color * rim * rim_energy + tex_e) * tint;
	METALLIC = metal;
	ROUGHNESS = rough;
}
