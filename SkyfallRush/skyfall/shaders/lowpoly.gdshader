shader_type spatial;
// Faceted "low-poly" look with a vertical colour gradient, glowing tops and rim light.
uniform vec3 col_bottom : source_color = vec3(0.1);
uniform vec3 col_top : source_color = vec3(0.4);
uniform vec3 emit_color : source_color = vec3(1.0);
uniform float emit_energy = 1.0;
uniform float rim_power = 2.5;
uniform float glow_top = 0.55;
varying float h;

void vertex() {
	h = clamp(VERTEX.y + 0.5, 0.0, 1.0);
}

void fragment() {
	vec3 n = normalize(cross(dFdx(VERTEX), dFdy(VERTEX)));
	if (dot(n, VIEW) < 0.0) {
		n = -n;
	}
	NORMAL = n;
	ALBEDO = mix(col_bottom, col_top, h);
	float rim = pow(1.0 - clamp(dot(n, VIEW), 0.0, 1.0), rim_power);
	EMISSION = emit_color * emit_energy * (rim * 0.9 + smoothstep(glow_top, 1.0, h) * 0.6 + 0.06);
	ROUGHNESS = 0.65;
}
