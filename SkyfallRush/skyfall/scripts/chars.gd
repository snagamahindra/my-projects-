extends RefCounted
## Playable characters, built from the supplied bird / cube / ship / bat images.

const LIST := [
	{"id": "ship_1", "name": "Violet Manta", "cost": 0, "speed": 1.00, "handle": 1.00, "fire": 1.00, "hull": 100, "trail": Color(0.75, 0.55, 1.0), "size": 3.4, "blurb": "Balanced starter ship."},
	{"id": "ship_6", "name": "White Swift", "cost": 0, "speed": 1.04, "handle": 1.05, "fire": 0.95, "hull": 90, "trail": Color(1, 1, 1), "size": 3.4, "blurb": "Light and nimble."},
	{"id": "ship_3", "name": "Paper Wing", "cost": 0, "speed": 0.98, "handle": 1.12, "fire": 1.00, "hull": 85, "trail": Color(0.8, 0.7, 1.0), "size": 3.4, "blurb": "Great handling, thin hull."},
	{"id": "ship_2", "name": "Aero Lancer", "cost": 250, "speed": 1.00, "handle": 0.95, "fire": 1.25, "hull": 100, "trail": Color(0.6, 0.8, 1.0), "size": 3.6, "blurb": "Fast-firing gunship."},
	{"id": "ship_4", "name": "Moth Glider", "cost": 350, "speed": 0.95, "handle": 1.20, "fire": 1.00, "hull": 100, "trail": Color(0.7, 0.8, 1.0), "size": 3.6, "blurb": "Floaty and agile."},
	{"id": "cube", "name": "Obsidian Cube", "cost": 300, "speed": 0.92, "handle": 0.85, "fire": 1.00, "hull": 150, "trail": Color(0.9, 0.9, 1.0), "size": 3.0, "blurb": "Heavy. Absorbs punishment."},
	{"id": "ship_7", "name": "Night Swift", "cost": 400, "speed": 1.08, "handle": 1.10, "fire": 1.00, "hull": 90, "trail": Color(0.5, 0.7, 1.0), "size": 3.4, "blurb": "Dark and quick."},
	{"id": "ship_5", "name": "Star Needle", "cost": 450, "speed": 1.12, "handle": 1.00, "fire": 1.00, "hull": 85, "trail": Color(0.9, 0.7, 1.0), "size": 3.4, "blurb": "Top-end speed."},
	{"id": "lumen_bird", "name": "Lumen", "cost": 500, "speed": 1.05, "handle": 1.15, "fire": 1.10, "hull": 95, "trail": Color(1.0, 0.95, 0.7), "size": 4.4, "blurb": "A glowing spirit bird."},
	{"id": "shadow_raven", "name": "Shadow Raven", "cost": 600, "speed": 1.05, "handle": 1.25, "fire": 1.00, "hull": 100, "trail": Color(0.4, 0.6, 1.0), "size": 4.0, "blurb": "Razor handling."},
	{"id": "bat_1", "name": "Eyebat", "cost": 500, "speed": 1.04, "handle": 1.15, "fire": 1.10, "hull": 105, "trail": Color(0.8, 0.4, 1.0), "size": 3.6, "blurb": "One giant eyeball, watching everything."},
	{"id": "ship_8", "name": "Crimson Orb", "cost": 800, "speed": 0.90, "handle": 0.90, "fire": 1.15, "hull": 170, "trail": Color(1.0, 0.4, 0.5), "size": 2.8, "blurb": "A rolling red tank."},
	{"id": "ship_9", "name": "Prism Bird", "cost": 1500, "speed": 1.12, "handle": 1.15, "fire": 1.15, "hull": 115, "trail": Color(1.0, 0.8, 0.3), "size": 4.0, "blurb": "The best of everything."},
]

static func get_char(id: String) -> Dictionary:
	for c in LIST:
		if c.id == id:
			return c
	return LIST[0]

static func tex(id: String) -> Texture2D:
	var path := "res://assets/characters/%s.png" % id
	if ResourceLoader.exists(path):
		return load(path)
	var img := Image.load_from_file(ProjectSettings.globalize_path(path))
	if img:
		return ImageTexture.create_from_image(img)
	return null

static func thumb(id: String) -> Texture2D:
	var path := "res://assets/thumbs/%s.png" % id
	if ResourceLoader.exists(path):
		return load(path)
	var img := Image.load_from_file(ProjectSettings.globalize_path(path))
	if img:
		return ImageTexture.create_from_image(img)
	return tex(id)
