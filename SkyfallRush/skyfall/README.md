# SKYFALL RUSH  (Godot 4.3+, GDScript, 100% offline)

Open `project.godot` in Godot 4.3 or newer and press F5. No external assets: audio is synthesised at
runtime, visuals are procedural meshes/shaders, characters are your supplied images (assets/characters).

## Controls
A/Left, D/Right move | S/Down slow | Space shield | Shift thrust | Q/E rotate (roll to fit narrow gaps)
Mouse: hold left button to fire at the crosshair (light auto-aim).
Keyboard fire: every enemy/boss shows its own key above it. Pool: W R T Y U I O P F G H J K L Z X C V B N M
(A, S, D, E, Q are never used). Esc pause, F11 fullscreen, F3 FPS.

## Content
- Sectors: Day, Night, Moon, Sun, Cosmic (own sky shader, lighting, fog, ground shader, obstacles, enemies, boss, music)
- Bosses: Sky Warden, Night Matriarch, Lunar Colossus, Solar Titan, The Cosmic Cube (3 phases: fans, bolt walls, minions)
- Modes: Endless, Boss Rush, Time Attack (120 s)
- 13 characters with stats (speed / handling / fire rate / hull), unlocked with coins
- Power-ups: Repair, Energy, Rapid Fire, Triple Shot, Magnet, EMP Bomb, Score x2
- Local progression in user://skyfall_save.json (coins, unlocks, best distance/score, settings)

## v2 changes
- Characters are animated rigs (scripts/charrig.gd): birds/bats flap split wings, jets flex + engine flame, cube breathes with orbiting motes, orb squashes with a spinning ring; all react to speed, thrust, steering, shooting and damage
- Race-the-Sun-2 style look: faceted low-poly obstacles (pyramids, obelisks, hex columns) with gradient + glowing tops, per-sector scenery (mountains, towers, volcanoes, floating crystals, rings), lane-edge ground lines, bloom and colour grading
- Much gentler start: slower ramp, 20+ s of empty sky, enemies after ~26 s, first boss at 2400+ m, weaker bolts, auto hull repair; Difficulty setting (Easy default / Normal / Hard)
- Interactive tutorial (first flight, or TUTORIAL button), ENTER skips it
- New: permanent Upgrades shop (armor, shield, thrust, coin magnet, weapon), enemy health bars, Time Warp and Aegis power-ups

## v3: real 3D characters
All 13 characters are now procedural low-poly 3D models (scripts/models.gd) animated by scripts/charrig.gd:
feathered birds flap with rippling feathers, bats beat membrane wings around a big eyeball, the manta/moth glide,
jets flex and burn, the Obsidian Cube hovers with a glowing eye, the Crimson Orb has orbiting gold rings.
Q/E now barrel-rolls the 3D ship. Rendering check: godot --path . --rendering-method gl_compatibility -- --rendertest

## v4
- Hangar shows baked 3D thumbnails + a live, auto-framed 3D studio preview (scripts/studio.gd)
- Lumen redesigned to match the reference bird (wide V feathered wings, fanned tail)
- Only one eyeball bat remains (Eyebat); night enemies and the Night boss are now 3D eyebats
- Cosmic boss uses a real 3D Obsidian Cube

## v5: image-accurate 3D characters, eyes forward
- Birds, ships and the eyebat are built FROM your images: each sprite's silhouette is inflated into a thick 3D relief (assets/models/*.res, baked by tools/bake_reliefs.py), textured with the image, and the wings flap with a vertex shader (rest dihedral + ripple).
- Every eye faces the direction of flight (-Z): bird eyes sit at the front of the head, the eyebat's iris/pupil point forward, the cube's eye is on its front corner. Enemies and bosses face the player instead.
- Cube and orb stay procedural 3D (they match the images exactly).

## Layout
scripts/main.gd (state machine + autotest) | menu.gd | game.gd (core) | enemy.gd | boss.gd | bolt.gd (pooled)
pickup.gd | obstacle.gd | hud.gd | maps.gd / chars.gd (data) | save.gd, sfx.gd (autoloads) | shaders/

## Performance
Quality Low/Med/High (3D render scale 70/85/100%, bloom, MSAA, particle counts). Analytic collisions (no physics bodies),
pooled projectiles, shared meshes/materials, one ground plane with a world-space shader, capped enemies/particles.

## Smoke test
godot --headless --path . --fixed-fps 60 -- --autotest
