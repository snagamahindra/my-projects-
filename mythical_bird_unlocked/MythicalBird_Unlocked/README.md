# MYTHICAL BIRD  v1.1.0-rc1

*Explore the Skies. Discover the Legends. Rule the Elements.*

A 3D bird-flight and elemental-combat game written in Python with Panda3D (offline single player).
This is the **release-candidate** build: 21 playable birds, five regions, five game modes, progression, and a
two-edition release (Standard and Unlocked).

> **Honest status.** You ran an earlier build on a real Windows PC and it worked. Everything added since (the 18 new
> birds, new controls, aim pointer, editions, release tooling) has been tested only by automated tests against a stub
> engine (`tests/`), which proves the game logic and wiring but **cannot judge how anything looks or feels, and cannot
> catch a wrong Panda3D call.** The one real-engine bug found so far (fog colour) was exactly that kind. Expect
> more small ones; the crash reporter below makes them easy to send.

## The engine (free) and the graphics/animation update

The game runs on **Panda3D, a free, open-source 3D engine (BSD licence)**, with Python; there is nothing to buy or
install separately (pip installs it). This update uses more of that engine and makes the birds and world move more
fluidly. Everything below is optional or fails safe (see *Known issues*).

**Birds, animation (all 21):**
- Each primary feather is its own joint: they **fan open** when gliding and landing, **bunch** when boosting or diving,
  and **ripple** along the wing on every beat.
- The **head is its own joint**: it looks into turns, stays level with the horizon as the body banks, and while perched the
  bird **breathes and glances around**.
- A real **wingbeat**: faster power downstroke, slower recovery, and the body rises and dips with it.
- **Banking**: the inner wing drops and the outer wing lifts in turns; the tail swings out and settles with spring dynamics.
- Smooth transitions between glide, flap, dive, landing flare, perch and takeoff crouch (no popping between poses).

**World and camera:**
- **Soft ground shadows** under every bird (grow and fade with altitude: the best depth cue in flight).
- **Wingtip ribbons** stream behind a fast or boosting bird (coloured by your flight trail) and **speed lines** rush past the
  camera at high speed.
- The camera **banks with you**, widens its view with speed and boost, kicks out in steep dives, sways gently, and shakes when you are hit.
- Terrain has **baked ambient occlusion** (hollows darker, crests lighter). Nights have **stars and a moon**.
- Optional **Visual effects** (Settings > Graphics): **Bloom** glow, or **Bloom + ambient occlusion**, using Panda3D's built-in
  CommonFilters. Default **Off**. If the GPU cannot do it the game turns it off and tells you; **F4** toggles it instantly if the screen ever looks wrong.

## The two editions

| | Standard | Unlocked |
|---|---|---|
| Birds | Earn them with coins | **All 21 owned** |
| Skins, trails, takeoff effects | Earn them | **All owned** |
| Kingdoms / fast travel | Discover them | **All discovered** |
| Coins | 0 at start | **100,000,000** (granted once) |
| Saves | `%APPDATA%\MythicalBird` | `%APPDATA%\MythicalBird_Unlocked` (separate) |
| Marked by | no `edition.txt` | `edition.txt` containing `unlocked` next to `main.py` |

Everything else is identical, and you can still earn coins, achievements and records in the Unlocked edition. The
title screen shows which edition is running. To turn a Standard folder into an Unlocked one, create `edition.txt`
containing the word `unlocked` beside `main.py` (the two editions never share saves).

## Install and run (Windows)

1. Install **Python 3.9 - 3.12** from python.org (tick *Add Python to PATH*).
2. Extract the zip fully (do not run it from inside the zip).
3. Double-click **`run_game.bat`**. The first run creates a private environment and downloads Panda3D (internet needed, a
   minute or two); the first launch also generates sounds and builds the world (10-30 s, the window may look frozen).

If PowerShell complains about scripts, use the `.bat` files or run `.venv\Scripts\python.exe main.py` directly.

**Troubleshooting**
- Slow, black screen, or a crash: double-click **`run_game_safe.bat`** (720p windowed, no shadows, low effects, no
  anti-aliasing). Your saves are not affected.
- If the game stops with an error, a message box names a **crash report** in
  `%APPDATA%\MythicalBird\logs\` (or `MythicalBird_Unlocked`). Send that file. `game.log` in the same folder records
  startup details including your graphics card.
- `run_game.bat --reset-settings` clears saved settings and key bindings (saves are kept).
- **F3** in game shows FPS and frame times.
- `run_tests.bat` runs the automated checks (no graphics card needed).

## Controls (all rebindable in Settings > Controls)

| Key | Action | Key | Action |
|---|---|---|---|
| **Shift** | Fly forward / accelerate | **1 / 2 / 3** | Attacks |
| **W** | Climb | **Q** | Dodge |
| **S** | Dive | **E** | Special ability |
| **A / D** | Turn left / right | **T** | Lock on |
| **Space** | Slow down / brake | **Tab** | Quick info |
| **Left Ctrl** | Boost (uses energy) | **Esc** | Pause |
| **F** | Take off / land | **F3 / F4** | Performance overlay / toggle visual effects |
| **R** | Barrel roll | Mouse | Camera |

Without Shift you glide at a steady cruise speed. The **aim pointer** `(+)` on screen shows where your next shot is
heading; it turns **red** when a target is in your aim cone (it is hidden in races, where attacks are off). Settings
saved by older versions get the new key layout once; keys you change afterwards are kept.

## The birds (21)

Every bird has its own model silhouette, flight tuning, three attacks and an E special. Costs are in coins.

**Core classes (13, from the design spec)**

| Bird | Element | Attacks (1 / 2 / 3) | Special (E) | Cost |
|---|---|---|---|---|
| Golden Eagle | Normal | Feather Shot / Feather Burst / Feather Storm | Hunter's Focus | free |
| Vortex Swift | Wind | Spin Attack / Tornado Spin / Rotating Feather Shield | Gyro Rush | 700 |
| Phoenix | Fire | Fireball / Flame Wings / Inferno Explosion | Rebirth Flame | 600 |
| Frost Owl | Ice | Ice Projectile / Frost Wave / Frozen Prison | Ice Armor | 600 |
| Sky Eagle | Wind | Wind Blade / Tornado / Air Dash | Tailwind | 800 |
| Thunder Falcon | Lightning | Lightning Bolt / Thunder Strike / Chain Lightning | Static Charge | 900 |
| Solar Seraph | Light | Light Beam / Radiant Shield / Solar Explosion | Sunlight | 1,000 |
| Shadow Raven | Dark | Shadow Projectile / Darkness Field / Shadow Teleport | Life Drain | 1,000 |
| Ghost Owl | Dark | Invisibility / Silent Feather / Shadow Ambush | Phase Step | 950 |
| Healing Crane | Nature | Healing Pulse / Regeneration Aura / Healing Wings | Sanctuary | 900 |
| Stone Eagle | Rock | Rock Projectile / Stone Shield / Earthquake | Granite Skin | 1,100 |
| Mirage Peacock | Light | Illusion Clone / Confusion Wave / Phantom Attack | Peacock Display | 1,100 |
| Garuda | Light | Divine Feather Barrage / Celestial Dive / Garuda's Wrath | Divine Aegis | 3,000 |

**Legendary birds (8)**

| Bird | Element | Attacks (1 / 2 / 3) | Special (E) | Cost |
|---|---|---|---|---|
| Tide Kingfisher | Water | Water Jet / Tidal Wave / Whirlpool | Tidal Veil | 1,500 |
| Verdant Macaw | Nature | Thorn Shot / Vine Prison / Bloom | Overgrowth | 1,500 |
| Venom Hummingbird | Poison | Toxic Dart / Venom Cloud / Plague Burst | Toxic Feast | 1,600 |
| Prism Condor | Crystal | Shard Volley / Prism Beam / Crystal Armor | Facet Focus | 1,800 |
| Echo Songbird | Sound | Sonic Screech / Resonance / Shatter Note | Resonant Flight | 1,700 |
| Chrono Dove | Time | Chrono Bolt / Time Slow / Temporal Rift | Rewind | 2,000 |
| Star Comet | Space | Star Bolt / Gravity Well / Meteor Rain | Warp Step | 2,000 |
| Cosmic Seraph | Cosmic | Nova Bolt / Black Hole / Big Bang | Cosmic Aegis | 2,500 |

Highlights: the **Poison hummingbird** can hover; the **Stone Eagle** is huge and slow; **Garuda** has the biggest
wingspan; the **Ghost Owl** is quiet and ambushes from behind; **Mirage Peacock** leaves decoys that enemies chase;
**Chrono Dove** slows enemies and can rewind its own injuries.
Elements: Fire > Nature, Water > Fire, Ice > Wind, Lightning > Water, Light <-> Dark, Rock resists Lightning, plus
Poison > Nature, Nature > Water, Rock > Ice, Sound > Crystal, Wind > Poison. Super-effective hits show an orange number.
Attack kinds: shots (some piercing), bursts, storms, waves, novas, prison, tornadoes, dashes, strikes, chain lightning,
lingering fields (damage, slow, poison, pull), teleports, ambush, shields, stealth, decoys, regeneration, lifesteal,
time slow. Statuses: burn, poison, slow, freeze/stun, confusion. Opponents (duel, survival) can be any bird; player-only
mechanics are mapped onto the closest AI behaviour.

## Game modes

- **Mythical World - Hunt**: five connected regions (Whispering Pines hub, Fire, Ice, Wind and Nature kingdoms) with
  their own terrain, weather, music and enemies; a Warden boss per kingdom; discovery rewards; fast travel.
- **Peaceful Exploration**: no enemies; 8-minute day/night cycle, 40 spirit wisps, 6 scenic perches.
- **One vs One Battle**: any bird against any bird, three arenas, best of three.
- **Bird Racing**: three tracks, race 3 AI or time-trial for medals.
- **Survival Battle**: endless escalating waves, a Warden every fifth wave, one life.

## Progression and economy

Coins come from kills, bosses, discoveries, wisps, perches, races, duels, survival waves and 20 achievements
(1,190 coins in total, one time). Spend them on birds, skins, trails and takeoff/landing effects. Cosmetics never change
stats (no pay-to-win). Three save slots, per-bird records, wardrobe with live preview.

| Income (Normal) | Coins | Spend | Coins |
|---|---|---|---|
| Enemy hawk | 50 | Core birds | 600 - 3,000 |
| Warden boss | 300 | Legendary birds | 1,500 - 2,500 |
| First visit to a kingdom | 30 | Skins | 150 - 350 |
| Wisp / full set / perch | 5 / +50 / 40 | Trails | 120 - 300 |
| Race place 1 / 2 / 3 / 4 | 120 / 70 / 40 / 15 | Takeoff effects | 150 - 200 |
| Time-trial medal | 15 / 30 / 60 (upgrades only) | **Everything** | **30,250** |
| Survival wave | 20 x wave (+100 x tier every 5) | | |
| Duel win | 100 | | |

These numbers are reasoned, not play-tested. Difficulty scales rewards (Easy x0.8 up to Legendary x3).

## Testing

`python -m tests.test_logic` checks the rules (flight, every attack mechanic, all 21 birds as player and as AI, economy,
saves, editions, release helpers). `python -m tests.test_smoke` drives the **whole game** (every menu, every mode, shop,
slots, the launcher and its crash path) against a stub engine, in either edition
(`MYTHICALBIRD_EDITION=unlocked python -m tests.test_smoke`). Both pass; neither can see pixels or hear audio.

## Known issues and gaps

- **The graphics/animation update is unverified on a real engine.** The maths (stroke shape, springs, banking, shadow and ribbon
  geometry, fallbacks) is tested; how it looks is not. Likely first things to tune: wing/finger amplitudes, ribbon width and
  brightness, shadow darkness, camera roll, bloom strength. Ribbons and shadows switch themselves off if they ever raise an error.
- Bloom / ambient occlusion rely on Panda3D's CommonFilters, which depend on the GPU and the installed Panda3D version; default Off.

- Unverified on a real engine: all new birds' models (proportions, the peacock fan, spiral ring, crystal spikes, halos),
  attack visuals, the aim pointer's placement, shadows (experimental, off by default), the new menu layouts (the
  collection now has Core/Legendary pages, the achievements list is dense), and audio levels.
- Balance is untested by human play: damage, cooldowns, costs, AI aggression. The AI fires noticeably less at a
  near-stationary target than at a moving one.
- The map is 1600 x 1600 (each kingdom about 500 units across): much smaller than the "giant world" in the original spec.
  No level-of-detail meshes or streaming; the world is built at startup.
- Only four kingdoms exist; no Lightning, Light, Dark or Rock territories. Ordinary birds circle and scatter but do not
  perch, feed or sleep. Lava does no damage. No water reflections, no image textures (so no texture-quality setting).
- Skins apply to your bird only. There is no gamepad support, no multiplayer (the code keeps rules separate from
  rendering to allow it later).
- `build_exe.bat` (PyInstaller) has never been run; `build_exe.bat unlocked` builds the Unlocked edition.
- Models are procedural geometry, not Blender art.

## Project structure

```
main.py                launcher (flags, crash reports)      edition.txt   present only in the Unlocked edition
run_game.bat  run_game_safe.bat  run_tests.bat  build_exe.bat  requirements.txt
mythicalbird/
  game.py        app, game loop, all modes          menus.py   every screen          hud.py   in-game HUD
  flight.py      player, flight model, buffs         enemy.py   AI                    combat.py attacks, projectiles, zones
  birds.py       bird data model, AI-safe attacks    roster.py  18 more birds         models.py procedural models + species styles
  world.py terrain.py regions.py weather.py ambient.py   audio.py   synthesised sound/music
  race.py survival.py exploration.py arena.py            cosmetics.py achievements.py savegame.py config.py
  perf.py (frame-time monitor)   release.py (version, crash logs, safe mode, GPU diagnostics)
  vfx.py (ground shadows, wingtip ribbons, speed lines)   postfx.py (optional bloom / ambient occlusion)
tests/           test_logic.py  test_smoke.py  fake_panda.py
```

## History

Phase 1 vertical slice (eagle, forest, one enemy) - Phase 2 bird system (Phoenix, Frost Owl, selection) - Phase 3
combat (elements, specials, duels) - Phase 4 world (regions, weather, bosses) - Phase 5 modes (racing, survival,
peaceful) - Phase 6 progression (cosmetics, achievements, slots) - Phase 7 polish (auto quality, shadows, ambience,
smoke tests) - Phase 8 release (all 21 birds, new controls, aim pointer, editions, crash reports, safe mode).
