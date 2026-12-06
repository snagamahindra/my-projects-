shader_type spatial;
render_mode cull_disabled;

uniform vec3 base_color : source_color = vec3(0.1);
uniform vec3 base_color2 : source_color = vec3(0.12);
uniform vec3 line_color : source_color = vec3(0.3, 0.6, 1.0);
uniform vec3 glow_color : source_color = vec3(1.0, 0.3, 0.0);
uniform int style = 0;
uniform float grid_size = 6.0;

varying vec3 wpos;

float hash21(vec2 p) { return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453); }
float vnoise(vec2 p) {
	vec2 i = floor(p);
	vec2 f = fract(p);
	f = f * f * (3.0 - 2.0 * f);
	return mix(mix(hash21(i), hash21(i + vec2(1.0, 0.0)), f.x),
			mix(hash21(i + vec2(0.0, 1.0)), hash21(i + vec2(1.0, 1.0)), f.x), f.y);
}
float fbm(vec2 p) {
	float a = 0.5;
	float s = 0.0;
	for (int i = 0; i < 4; i++) {
		s += a * vnoise(p);
		p *= 2.03;
		a *= 0.5;
	}
	return s;
}

void vertex() {
	wpos = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
}

void fragment() {
	vec2 p = wpos.xz;
	vec2 gp = p / grid_size;
	vec2 g = abs(fract(gp - 0.5) - 0.5) / max(fwidth(gp), vec2(0.0001));
	float line = 1.0 - clamp(min(g.x, g.y), 0.0, 1.0);
	vec3 col = base_color;
	vec3 emis = vec3(0.0);
	if (style == 0) {
		float pulse = 0.5 + 0.5 * sin(p.y * 0.07 + TIME * 3.0);
		col = mix(base_color, base_color2, vnoise(p * 0.1));
		emis = line_color * line * (0.9 + pulse * 1.2);
	} else if (style == 1) {
		float n = fbm(p * 0.045);
		float crack = 1.0 - smoothstep(0.0, 0.05, abs(n - 0.52));
		float n2 = fbm(p * 0.22);
		col = mix(base_color, base_color2, n2);
		emis = glow_color * crack * (1.6 + 0.6 * sin(TIME * 2.0 + n * 25.0));
		emis += line_color * line * 0.12;
	} else if (style == 2) {
		float n = fbm(p * 0.07);
		col = mix(base_color2, base_color, n);
		float c = vnoise(p * 0.04);
		float ring = 1.0 - smoothstep(0.0, 0.03, abs(c - 0.62));
		col *= 1.0 - ring * 0.45;
		col += vec3(0.04) * vnoise(p * 1.5);
		emis = line_color * line * 0.05;
	} else if (style == 3) {
		float stripes = step(0.5, fract(p.y / 24.0));
		col = mix(base_color, base_color2, stripes);
		col *= 0.88 + 0.25 * fbm(p * 0.3);
		emis = line_color * line * 0.06;
	} else {
		float n = fbm(p * 0.03 + vec2(TIME * 0.02, 0.0));
		col = mix(base_color, base_color2, n);
		emis = glow_color * pow(n, 3.0) * 1.4 + line_color * line * 0.7;
	}
	// track edge lines + dimmer off-track ground (Race-the-Sun style lane)
	float ax = abs(p.x);
	float edge = 1.0 - smoothstep(0.0, 0.5, abs(ax - 15.6));
	col *= mix(1.0, 0.72, smoothstep(15.6, 17.0, ax));
	emis += line_color * edge * 1.6;
	float dash = step(0.5, fract(p.y / 8.0)) * (1.0 - smoothstep(0.0, 0.25, abs(p.x)));
	emis += line_color * dash * 0.5;
	ALBEDO = col;
	EMISSION = emis;
	ROUGHNESS = 0.9;
	METALLIC = 0.0;
}
