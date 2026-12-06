shader_type sky;

uniform vec3 top_color : source_color = vec3(0.1, 0.3, 0.8);
uniform vec3 horizon_color : source_color = vec3(0.8, 0.9, 1.0);
uniform vec3 bottom_color : source_color = vec3(0.3, 0.4, 0.5);
uniform float star_amount = 0.0;
uniform float nebula_amount = 0.0;
uniform vec3 nebula_a : source_color = vec3(0.9, 0.1, 0.7);
uniform vec3 nebula_b : source_color = vec3(0.1, 0.5, 1.0);
uniform vec3 body_dir = vec3(0.0, 0.3, -1.0);
uniform vec3 body_color : source_color = vec3(1.0, 0.9, 0.6);
uniform float body_size = 0.997;

float hash31(vec3 p) {
	p = fract(p * 0.3183099 + vec3(0.1, 0.2, 0.3));
	p *= 17.0;
	return fract(p.x * p.y * p.z * (p.x + p.y + p.z));
}

void sky() {
	vec3 d = normalize(EYEDIR);
	float h = d.y;
	vec3 col = mix(horizon_color, top_color, smoothstep(0.0, 0.65, h));
	if (h < 0.0) {
		col = mix(horizon_color, bottom_color, smoothstep(0.0, -0.3, h));
	}
	if (star_amount > 0.0) {
		vec3 q = d * 150.0;
		vec3 id = floor(q);
		float r = hash31(id);
		vec3 f = fract(q) - 0.5;
		float s = smoothstep(0.14, 0.0, length(f)) * step(1.0 - star_amount, r);
		col += vec3(s) * (0.6 + 0.6 * hash31(id + 7.0)) * step(0.0, h + 0.05);
	}
	if (nebula_amount > 0.0) {
		float n = sin(d.x * 5.0 + sin(d.y * 7.0 + TIME * 0.03) * 2.0) * sin(d.z * 4.0 + d.y * 3.0) * 0.5 + 0.5;
		col += mix(nebula_a, nebula_b, n) * n * n * nebula_amount * smoothstep(-0.1, 0.4, h + 0.2);
	}
	float dd = dot(d, normalize(body_dir));
	float disc = smoothstep(body_size, body_size + 0.002, dd);
	float halo = pow(max(dd, 0.0), 20.0) * 0.45;
	col += body_color * (disc * 1.7 + halo);
	COLOR = col;
}
