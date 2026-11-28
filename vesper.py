from dataclasses import dataclass
from math import atan2, cos, hypot, sin, tau

from pico2d import SDL_KEYDOWN, SDL_KEYUP, SDLK_i, SDLK_j, SDLK_k, SDLK_l, SDLK_o, SDLK_u, draw_line, load_image

from character import Character
from arrow_rain import ArrowRain
from trigger_shockwave import TriggerShockwave
from eclipse_hunt import EclipseHunt
from black_moon import BlackMoon


class AmethystAwakening(TriggerShockwave):
    GATHER_TIME = .14
    OPEN_TIME = .26
    FADE_TIME = .52

    def draw_wings(self, image, x, y):
        if self.elapsed < self.GATHER_TIME:
            return
        opening = min(1, (self.elapsed - self.GATHER_TIME) / self.OPEN_TIME)
        spread = 1 - (1 - opening) ** 3
        fade = max(0, (self.elapsed - self.GATHER_TIME - self.OPEN_TIME)
                   / (self.EXPAND_TIME + self.FADE_TIME - self.GATHER_TIME - self.OPEN_TIME))
        width = self.RADIUS * (0.18 + 1.82 * spread)
        height = self.RADIUS * (.26 + .88 * spread)
        image.opacify((.4 + .6 * spread) * max(0, 1 - fade))
        image.draw(x, y + height * .25 + fade * 28, width, height)

    def draw_sparks(self, bow_x, bow_y, x, y):
        gathering = self.elapsed < self.GATHER_TIME
        if gathering:
            t = self.elapsed / self.GATHER_TIME
            center_x, center_y = bow_x, bow_y
            radius, size = 62 * (1 - t), 2 + 3 * t
        else:
            t = (self.elapsed - self.GATHER_TIME) / (self.EXPAND_TIME + self.FADE_TIME - self.GATHER_TIME)
            center_x, center_y = x, y
            radius, size = self.RADIUS * (1 - (1 - t) ** 2), 7 * (1 - t)
        for i in range(12):
            angle = tau * i / 12 + (.65 * t if gathering else .65)
            distance = radius * (.72 if i % 2 else 1)
            px = center_x + cos(angle) * distance
            py = center_y + sin(angle) * distance * .62
            draw_line(px - size, py, px + size, py, 180, 82, 255)
            draw_line(px, py - 1.6 * size, px, py + 1.6 * size, 231, 189, 255)


@dataclass
class SpiritArrow:
    x: float
    y: float
    vx: float
    vy: float
    damage: int
    remaining: float = 1100
    scale: float = 1.0

    def advance(self, dt, enemies):
        speed = hypot(self.vx, self.vy)
        length = min(speed * dt, self.remaining)
        dx, dy = self.vx / speed, self.vy / speed
        first, nearest = None, length
        for enemy in enemies:
            if enemy.health <= 0:
                continue
            ex, ey = enemy.x - self.x, enemy.y - self.y
            along = ex * dx + ey * dy
            across = ex * dy - ey * dx
            radius = enemy.HIT_RADIUS + 4 * self.scale
            if abs(across) > radius:
                continue
            half_chord = (radius ** 2 - across ** 2) ** .5
            entry = max(0, along - half_chord)
            if along + half_chord >= 0 and entry <= nearest:
                first, nearest = enemy, entry
        if first is not None:
            first.take_damage(self.damage)
            return False
        self.x += dx * length
        self.y += dy * length
        self.remaining -= length
        return self.remaining > 0

    def draw(self):
        speed = hypot(self.vx, self.vy)
        dx, dy = self.vx / speed, self.vy / speed
        length, width = 60 * self.scale, 3 * self.scale
        head_length, head_width = 11 * self.scale, 5 * self.scale
        tail_x, tail_y = self.x - length * dx, self.y - length * dy
        draw_line(tail_x, tail_y, self.x, self.y, 234, 201, 255)
        for side in (-1, 1):
            draw_line(tail_x - dy * side * width, tail_y + dx * side * width,
                      self.x, self.y, 180, 77, 255)
            draw_line(self.x, self.y, self.x - head_length * dx - head_width * side * dy,
                      self.y - head_length * dy + head_width * side * dx, 246, 220, 255)


class Vesper(Character):
    CRIMSON_ENABLED = False
    TRIGGER_WAVE = AmethystAwakening
    HUMAN_SHEET = 'assets/vesper/human.png'
    DEMON_SHEET = 'assets/vesper/demon.png'
    SHOT_INTERVAL = 0.095
    FAN_ANGLE_STEP = .21
    CELL = 320

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.arrows = []
        self.shot_time = None
        self.shot_facing = self.face_dir
        self.shot_is_fan = False
        self.rain = None
        self.eclipse = None
        self.eclipse_cooldown = 0.0
        self.black_moon = None
        self.black_moon_cooldown = 0.0
        self.hitstop_remaining = 0.0
        self.shake_remaining = 0.0

    def _load_images(self):
        self.images = {
            'human': load_image(self.HUMAN_SHEET),
            'demon': load_image(self.DEMON_SHEET),
            'wings': load_image('assets/vesper/trigger_wings.png'),
            'skyshot': load_image('assets/vesper/skyshot.png'),
            'witchfire': load_image('assets/vesper/witchfire.png'),
            'rain_arrow': load_image('assets/vesper/rain_arrow.png'),
        }

    def clear_stage_attacks(self):
        super().clear_stage_attacks()
        self.shot_time = None
        self.shot_is_fan = False
        self.arrows.clear()
        self.rain = None
        self.eclipse = None
        self.eclipse_cooldown = 0.0
        self.black_moon = None
        self.black_moon_cooldown = 0.0
        self.hitstop_remaining = self.shake_remaining = 0.0

    def eclipse_impact(self):
        if self.eclipse and not self.eclipse.impact_played:
            self.eclipse.impact_played = True
            self.hitstop_remaining = .045
            self.shake_remaining = .20

    def advance_feedback(self, dt):
        self.shake_remaining = max(0, self.shake_remaining - dt)
        paused = min(dt, self.hitstop_remaining)
        self.hitstop_remaining -= paused
        return dt - paused

    def take_damage(self, amount):
        if self.eclipse and self.eclipse.controlling and self.eclipse.evading:
            return
        super().take_damage(amount)
        if self.health <= 0:
            self.clear_stage_attacks()

    def handle_event(self, event):
        if event.type in (SDL_KEYDOWN, SDL_KEYUP):
            if event.key == SDLK_o:
                if event.type == SDL_KEYUP:
                    if event.key in self.pressed_keys:
                        self.pressed_keys.remove(event.key)
                elif event.key not in self.pressed_keys:
                    self.pressed_keys.append(event.key)
                    if (self.health > 0 and self.eclipse is None and self.eclipse_cooldown <= 1e-10
                            and not (self.black_moon and self.black_moon.controlling)
                            and not (self.rain and self.rain.aiming)):
                        self.shot_time = None
                        self.eclipse = EclipseHunt(self)
                        self.eclipse_cooldown = EclipseHunt.COOLDOWN
                        self.fall()
                        self._set_frame(2)
                        self.velocity_y = 0
                return
            if event.key == SDLK_k:
                if event.type == SDL_KEYUP:
                    if event.key in self.pressed_keys:
                        self.pressed_keys.remove(event.key)
                elif event.key not in self.pressed_keys:
                    self.pressed_keys.append(event.key)
                    if (self.health > 0 and self.black_moon is None and self.black_moon_cooldown <= 1e-10
                            and not (self.eclipse and self.eclipse.controlling)
                            and not (self.rain and self.rain.aiming)):
                        self.shot_time = None
                        self.black_moon = BlackMoon(self)
                        self.black_moon_cooldown = BlackMoon.COOLDOWN
                return
            if (((self.eclipse and self.eclipse.controlling)
                 or (self.black_moon and self.black_moon.controlling)) and event.type == SDL_KEYDOWN
                    and event.key in (SDLK_u, SDLK_i, SDLK_j, SDLK_l)):
                if event.key not in self.pressed_keys:
                    self.pressed_keys.append(event.key)
                return
            if event.key == SDLK_l and event.type == SDL_KEYDOWN and self.demon_remaining > 0:
                if event.key not in self.pressed_keys:
                    self.pressed_keys.append(event.key)
                    if self.rain is None and self.health > 0:
                        self.shot_time = None
                        self.rain = ArrowRain(self.face_dir)
                return
            if event.key in (SDLK_u, SDLK_i) and event.type == SDL_KEYDOWN:
                if event.key not in self.pressed_keys:
                    self.pressed_keys.append(event.key)
                    if (self.health > 0 and self.shot_time is None
                            and not (self.rain and self.rain.aiming)):
                        self.shot_time = 0.0
                        self.shot_facing = self.face_dir
                        self.shot_is_fan = event.key == SDLK_i
                return
        super().handle_event(event)

    def _release_arrow(self):
        direction = self.shot_facing
        x, y = self.x + direction * 42, self.y + 124
        # 시선 앞 가까운 적에만 조준을 조금 보정해 낮은 지상 몬스터도 맞힙니다.
        targets = (enemy for enemy in self.enemies if enemy.health > 0
                   and 0 < (enemy.x - x) * direction <= 1050
                   and abs(enemy.y - y) <= 85)
        target = min(targets, key=lambda enemy: abs(enemy.x - x), default=None)
        angle = atan2(target.y - y, abs(target.x - x)) if target else 0.0
        empowered = self.demon_remaining > 0
        if self.shot_is_fan:
            half_count = 4 if empowered else 3
            spreads = [i * self.FAN_ANGLE_STEP for i in range(-half_count, half_count + 1)]
            damage = 30 if empowered else 26
        else:
            spreads = (-.085, 0, .085) if empowered else (0,)
            damage = 22 if empowered else 30
        for spread in spreads:
            self.arrows.append(SpiritArrow(x, y, direction * 1060 * cos(angle + spread),
                                          1060 * sin(angle + spread), damage,
                                          scale=1.4 if self.shot_is_fan else 1.0))

    def _update_step(self, dt):
        self.eclipse_cooldown = max(0, self.eclipse_cooldown - dt)
        self.black_moon_cooldown = max(0, self.black_moon_cooldown - dt)
        if not (self.eclipse and self.eclipse.controlling):
            super()._update_step(dt)
        if self.eclipse and self.eclipse.update(dt, self):
            self.eclipse = None
        if self.black_moon and self.black_moon.update(dt, self):
            self.black_moon = None
        if self.rain and self.rain.update(dt, self):
            self.rain = None
        self.arrows = [arrow for arrow in self.arrows if arrow.advance(dt, self.enemies)]
        if self.shot_time is not None:
            previous = self.shot_time
            self.shot_time += dt
            if previous < 2 * self.SHOT_INTERVAL <= self.shot_time:
                self._release_arrow()
            if self.shot_time >= 4 * self.SHOT_INTERVAL:
                self.shot_time = None

    def _move_x(self, distance):
        if not ((self.rain and self.rain.aiming)
                or (self.black_moon and self.black_moon.controlling)):
            super()._move_x(distance)

    def _draw_body(self):
        row = {'IDLE': 0, 'RUN': 1, 'JUMP': 3}[self.state]
        frame, facing = self.frame, self.face_dir
        if self.shot_time is not None:
            row, frame, facing = 2, int(self.shot_time / self.SHOT_INTERVAL), self.shot_facing
        image = self.images['demon' if self.demon_remaining > 0 else 'human']
        size = self.CELL * self.DRAW_SCALE
        image.clip_composite_draw(frame * self.CELL, (3 - row) * self.CELL,
                                  self.CELL, self.CELL, 0, 'h' if facing < 0 else '',
                                  self.x, self.y + (300 - self.CELL / 2) * self.DRAW_SCALE,
                                  size, size)

    def draw(self):
        if self.black_moon:
            self.black_moon.draw_ground()
        if self.shockwave is not None:
            self.shockwave.draw_wings(self.images['wings'], self.x, self.y + 105)
        if self.eclipse and self.eclipse.controlling:
            self.eclipse.draw_archer(self)
        elif self.black_moon and self.black_moon.controlling:
            self.black_moon.draw_archer(self)
        elif self.rain and self.rain.aiming:
            self.rain.draw_archer(self, self.images['skyshot'])
        else:
            self._draw_body()
        if self.shockwave is not None:
            facing = self.shot_facing if self.shot_time is not None else self.face_dir
            bow_offset = 48 if self.shot_time is not None else -22
            self.shockwave.draw_sparks(self.x + facing * bow_offset, self.y + 95,
                                       self.shockwave.x, self.shockwave.y)
        for arrow in self.arrows:
            arrow.draw()
        if self.rain:
            self.rain.draw_effects(self.images['witchfire'], self.images['rain_arrow'])
        if self.eclipse:
            self.eclipse.draw_effects(self)
        if self.black_moon:
            self.black_moon.draw_effects(self)
