"""In-game HUD: health, stamina, coins, abilities + cooldowns, minimap, notifications."""
import math

from direct.gui import DirectGuiGlobals as DGG
from direct.gui.DirectGui import DirectFrame, DirectWaitBar
from direct.gui.OnscreenText import OnscreenText
from panda3d.core import Point2, Point3, TextNode

from .config import pretty_key

MAP_HALF = 0.2
MAP_RANGE = 320.0


def _bar(parent, pos, w, color):
    return DirectWaitBar(parent=parent, range=100, value=100, barColor=color,
                         frameColor=(0, 0, 0, 0.55), frameSize=(0, w, -0.016, 0.016), pos=pos,
                         relief=DGG.FLAT)


class HUD:
    def __init__(self, app):
        self.app = app
        s = app.settings
        self.root = app.aspect2d.attachNewNode("hud")
        tl, tr, bc = app.a2dTopLeft.attachNewNode("tl"), app.a2dTopRight.attachNewNode("tr"), \
            app.a2dBottomCenter.attachNewNode("bc")
        self.bl = app.a2dBottomLeft.attachNewNode("bl")
        self.tc = app.a2dTopCenter.attachNewNode("tc")
        self.nodes = [tl, tr, bc, self.bl, self.tc, self.root]

        self.name = OnscreenText(parent=tl, text="", pos=(0.06, -0.09), scale=0.058, fg=(1, 1, 1, 1),
                                 shadow=(0, 0, 0, 0.8), align=TextNode.ALeft)
        self.hp_label = OnscreenText(parent=tl, text="HP", pos=(0.06, -0.152), scale=0.034, fg=(1, 0.8, 0.8, 1),
                                     align=TextNode.ALeft)
        self.hp = _bar(tl, (0.14, 0, -0.145), 0.5, (0.85, 0.2, 0.22, 1))
        self.en_label = OnscreenText(parent=tl, text="EN", pos=(0.06, -0.202), scale=0.034, fg=(0.8, 0.95, 1, 1),
                                     align=TextNode.ALeft)
        self.en = _bar(tl, (0.14, 0, -0.195), 0.5, (0.25, 0.7, 0.95, 1))
        self.coins = OnscreenText(parent=self.tc, text="", pos=(0, -0.09), scale=0.065, fg=(1, 0.86, 0.3, 1),
                                  shadow=(0, 0, 0, 0.8))
        self.region = OnscreenText(parent=self.tc, text="", pos=(0, -0.26), scale=0.085, fg=(1, 1, 1, 0),
                                   shadow=(0, 0, 0, 0))
        self.region_sub = OnscreenText(parent=self.tc, text="", pos=(0, -0.33), scale=0.045, fg=(1, 1, 1, 0))
        self.region_t = 0.0
        self.duel_text = OnscreenText(parent=self.tc, text="", pos=(0, -0.17), scale=0.05, fg=(1, 0.9, 0.6, 1),
                                      shadow=(0, 0, 0, 0.8), mayChange=True)
        self.readout = OnscreenText(parent=self.bl, text="", pos=(0.06, 0.07), scale=0.042, fg=(1, 1, 1, 0.9),
                                    shadow=(0, 0, 0, 0.8), align=TextNode.ALeft)
        self.hint = OnscreenText(parent=self.bl, text="", pos=(0.06, 0.13), scale=0.036, fg=(1, 1, 0.7, 0.9),
                                 shadow=(0, 0, 0, 0.8), align=TextNode.ALeft)
        self.lock = OnscreenText(parent=app.aspect2d, text="[   ]", scale=0.09, fg=(1, 0.25, 0.2, 1),
                                 shadow=(0, 0, 0, 0.8))
        self.lock.hide()
        self.aim = OnscreenText(parent=app.aspect2d, text="(+)", scale=0.07, fg=(1, 1, 0.8, 0.9),
                                shadow=(0, 0, 0, 0.9), mayChange=True)
        self.aim.hide()
        self.aim_enabled = True
        self.marker = OnscreenText(parent=app.aspect2d, text="", scale=0.055, fg=(0.5, 1, 1, 1),
                                   shadow=(0, 0, 0, 0.9), mayChange=True)
        self.marker.hide()
        self.notices = []

        # abilities
        self.slots = []
        self.extra = []                      # dodge (Q) and special (E)
        for i in range(5):
            x = -0.37 + i * 0.17 + (0.04 if i >= 3 else 0.0)
            f = DirectFrame(parent=bc, frameColor=(0.05, 0.08, 0.14, 0.75), frameSize=(-0.07, 0.07, -0.07, 0.07),
                            pos=(x, 0, 0.11))
            ov = DirectFrame(parent=f, frameColor=(0, 0, 0, 0.65), frameSize=(-0.07, 0.07, -0.07, -0.07))
            key = OnscreenText(parent=f, text="", pos=(0, 0.02), scale=0.07, fg=(1, 1, 1, 1))
            nm = OnscreenText(parent=f, text="", pos=(0, -0.105), scale=0.03, fg=(0.9, 0.95, 1, 1))
            cd = OnscreenText(parent=f, text="", pos=(0, -0.035), scale=0.045, fg=(1, 0.9, 0.5, 1))
            (self.slots if i < 3 else self.extra).append((f, ov, key, nm, cd))

        # minimap
        self.map = DirectFrame(parent=tr, frameColor=(0.03, 0.08, 0.12, 0.6),
                               frameSize=(-MAP_HALF, MAP_HALF, -MAP_HALF, MAP_HALF), pos=(-0.27, 0, -0.27))
        self.map_ring = DirectFrame(parent=self.map, frameColor=(1, 1, 1, 0.12),
                                    frameSize=(-0.003, 0.003, -MAP_HALF, MAP_HALF))
        self.map_ring2 = DirectFrame(parent=self.map, frameColor=(1, 1, 1, 0.12),
                                     frameSize=(-MAP_HALF, MAP_HALF, -0.003, 0.003))
        self.me = DirectFrame(parent=self.map, frameColor=(0.3, 1, 1, 1), frameSize=(-0.012, 0.012, -0.012, 0.012))
        self.north = OnscreenText(parent=self.map, text="N", scale=0.045, fg=(1, 1, 1, 1))
        self.dots = [DirectFrame(parent=self.map, frameColor=(1, 0.25, 0.2, 1), frameSize=(-0.011, 0.011, -0.011, 0.011))
                     for _ in range(6)]
        self.map_label = OnscreenText(parent=tr, text="", pos=(-0.27, -0.52), scale=0.034, fg=(1, 1, 1, 0.8))

        # bird info panel (Tab)
        self.info = DirectFrame(parent=app.aspect2d, frameColor=(0.04, 0.07, 0.12, 0.85),
                                frameSize=(-0.55, 0.55, -0.4, 0.4), pos=(0, 0, 0))
        self.info_text = OnscreenText(parent=self.info, text="", pos=(-0.5, 0.32), scale=0.045, fg=(1, 1, 1, 1),
                                      align=TextNode.ALeft, mayChange=True)
        self.info.hide()

        self.death = OnscreenText(parent=app.aspect2d, text="", scale=0.1, fg=(1, 0.4, 0.35, 1),
                                  shadow=(0, 0, 0, 1), pos=(0, 0.05))
        self.death.hide()
        self.hide()

    # ------------------------------------------------------------------
    def show(self):
        for n in self.nodes:
            n.show()
        self.info.hide()
        self.refresh_keys()

    def hide(self):
        for n in self.nodes:
            n.hide()
        self.lock.hide()
        self.aim.hide()
        self.marker.hide()
        self.info.hide()
        self.death.hide()

    def refresh_keys(self):
        keys = self.app.settings.keys
        bird = self.app.player.d
        for i, (f, ov, key, nm, cd) in enumerate(self.slots):
            key.setText(pretty_key(keys[f"attack{i+1}"]))
            nm.setText(bird.attacks[i].name if i < len(bird.attacks) else "")
        for (f, ov, key, nm, cd), act, label in zip(self.extra, ("defend", "special"),
                                                     ("Dodge", bird.special.name if bird.special else "")):
            key.setText(pretty_key(keys[act]))
            nm.setText(label)

    def notify(self, text, color=(1, 1, 1, 1)):
        t = OnscreenText(parent=self.app.aspect2d, text=text, scale=0.055, fg=color, shadow=(0, 0, 0, 0.9),
                         pos=(0, 0.55 - 0.07 * len(self.notices)))
        self.notices.append([t, 2.6])

    def show_region(self, name, sub):
        self.region.setText(name)
        self.region_sub.setText(sub)
        self.region_t = 4.5

    def toggle_info(self):
        if self.info.isHidden():
            b = self.app.player.d
            lines = [b.name + "  -  " + b.element, ""]
            lines += [b.description[:48], b.description[48:96], ""]
            lines += [f"Health {int(b.max_health)}   Energy {int(b.max_stamina)}",
                      f"Speed {int(b.glide_speed)}-{int(b.max_speed)}   Turn {int(b.turn_rate)}", ""]
            for i, a in enumerate(b.attacks):
                lines.append(f"{i+1}. {a.name}  dmg {int(a.damage)}  cd {a.cooldown}s")
            self.info_text.setText("\n".join(lines))
            self.info.show()
        else:
            self.info.hide()

    # ------------------------------------------------------------------
    def update(self, dt, player, enemies, coins, region):
        self.name.setText(player.d.name)
        self.hp["value"] = 100 * player.hp / player.max_hp
        self.en["value"] = 100 * player.stamina / player.d.max_stamina
        self.en["barColor"] = (0.9, 0.55, 0.2, 1) if player.exhausted else (0.25, 0.7, 0.95, 1)
        self.coins.setText(f"Coins: {coins}")
        mode = {"flying": "Flying", "landing": "Landing", "landed": "Perched", "takeoff": "Taking off"}[player.mode]
        tags = [n.capitalize() for n in list(player.status) + list(player.buffs)]
        if player.in_updraft:
            tags.append("Updraft")
        extra = ("   [" + ", ".join(tags) + "]") if tags else ""
        self.readout.setText(f"{mode}   Speed {player.speed:4.0f}   Altitude {max(0, player.altitude):4.0f}{extra}")
        keys = self.app.settings.keys
        if player.mode == "landed":
            self.hint.setText(f"Press {pretty_key(keys['takeoff_land'])} or {pretty_key(keys['ascend'])} to take off")
        elif player.altitude < 26 and player.mode == "flying":
            self.hint.setText(f"Press {pretty_key(keys['takeoff_land'])} to land")
        else:
            self.hint.setText("")

        for i, (f, ov, key, nm, cd) in enumerate(self.slots):
            if i >= len(player.d.attacks):
                continue
            a = player.d.attacks[i]
            cdv = player.cooldowns[i]
            frac = cdv / a.cooldown if a.cooldown else 0
            ov["frameSize"] = (-0.07, 0.07, -0.07, -0.07 + 0.14 * frac)
            cd.setText(f"{cdv:.1f}" if cdv > 0.05 else "")
            f["frameColor"] = (0.05, 0.08, 0.14, 0.75) if player.stamina >= a.energy else (0.25, 0.08, 0.08, 0.75)

        # dodge (Q) and special (E)
        sp = player.d.special
        for (f, ov, key, nm, cd), cdv, total, cost in (
                (self.extra[0], player.dodge_cd, player.d.dodge_cd, player.d.dodge_cost),
                (self.extra[1], player.special_cd, sp.cooldown if sp else 0, sp.energy if sp else 0)):
            frac = cdv / total if total else (1.0 if sp is None else 0.0)
            ov["frameSize"] = (-0.07, 0.07, -0.07, -0.07 + 0.14 * min(1.0, frac))
            cd.setText(f"{cdv:.1f}" if cdv > 0.05 else "")
            f["frameColor"] = (0.05, 0.08, 0.14, 0.75) if (player.stamina >= cost and (total or sp)) \
                else (0.25, 0.08, 0.08, 0.75)

        # minimap (heading-up)
        h = math.radians(player.heading)
        ch, sh = math.cos(h), math.sin(h)
        scale = MAP_HALF / MAP_RANGE
        for k, dot in enumerate(self.dots):
            if k < len(enemies) and not enemies[k].dead:
                d = enemies[k].pos - player.pos
                lx, ly = d.x * ch + d.y * sh, -d.x * sh + d.y * ch
                m = math.hypot(lx, ly)
                if m > MAP_RANGE:
                    lx, ly = lx / m * MAP_RANGE, ly / m * MAP_RANGE
                dot.setPos(lx * scale, 0, ly * scale)
                dot.show()
            else:
                dot.hide()
        self.north.setPos(math.sin(h) * (MAP_HALF - 0.025), math.cos(h) * (MAP_HALF - 0.035) - 0.015)
        self.map_label.setText(region)

        # region banner
        if self.region_t > 0:
            self.region_t -= dt
            a = max(0.0, min(1.0, self.region_t, (4.5 - self.region_t) * 2))
            self.region["fg"] = (1, 1, 1, a)
            self.region["shadow"] = (0, 0, 0, a)
            self.region_sub["fg"] = (1, 1, 1, a)

        # notifications
        for n in self.notices[:]:
            n[1] -= dt
            n[0]["fg"] = (1, 1, 1, max(0.0, min(1.0, n[1] * 2)))
            if n[1] <= 0:
                n[0].destroy()
                self.notices.remove(n)
        for i, n in enumerate(self.notices):
            n[0].setPos(0, 0.58 - 0.07 * i)

        # shooting pointer: where your next shot is heading (turns red over a target)
        self._update_aim(player, enemies)

        # lock-on reticle
        tgt = player.lock
        if tgt is not None and not tgt.dead:
            p3 = self.app.cam.getRelativePoint(self.app.render, tgt.pos)
            p2 = Point2()
            if p3.y > 0 and self.app.camLens.project(p3, p2):
                self.lock.setPos(p2.x * self.app.getAspectRatio(), p2.y - 0.03)
                self.lock.show()
            else:
                self.lock.hide()
        else:
            self.lock.hide()

    def _update_aim(self, player, enemies):
        if not self.aim_enabled or player.dead:
            self.aim.hide()
            return
        point, on_target = player.aim_point(enemies)
        p3 = self.app.cam.getRelativePoint(self.app.render, point)
        p2 = Point2()
        if p3.y > 0 and self.app.camLens.project(p3, p2):
            self.aim.setPos(p2.x * self.app.getAspectRatio(), p2.y - 0.025)
            self.aim.setFg((1, 0.3, 0.25, 1) if on_target else (1, 1, 0.8, 0.9))
            self.aim.show()
        else:
            self.aim.hide()

    def set_duel_text(self, text):
        """Mode status line under the coin counter (duel score, race info, survival wave, clock...)."""
        self.duel_text.setText(text)

    def set_marker(self, world_pos, text, color=(0.5, 1, 1, 1)):
        """Waypoint marker that sticks to a world point, or to the screen edge when it is off-screen."""
        if world_pos is None:
            self.marker.hide()
            return
        from panda3d.core import Point2, Point3
        app = self.app
        rel = app.cam.getRelativePoint(app.render, Point3(*world_pos))
        p2 = Point2()
        ar = app.getAspectRatio()
        if rel.y > 1.0 and app.camLens.project(rel, p2) and abs(p2.x) < 0.92 and abs(p2.y) < 0.9:
            x, y, txt = p2.x * ar, p2.y, "v " + text
        else:
            side = 1 if rel.x >= 0 else -1
            x, y, txt = side * 0.88 * ar, 0.0, (text + " >>") if side > 0 else ("<< " + text)
        self.marker.setPos(x, y)
        self.marker.setText(txt)
        self.marker.setFg(color)
        self.marker.show()

    def show_death(self, on):
        if on:
            self.death.setText("DEFEATED")
            self.death.show()
        else:
            self.death.hide()
