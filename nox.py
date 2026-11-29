"""녹스 — 금서의 계약자."""
from dataclasses import dataclass
from math import atan2, cos, sin

from pico2d import (
    SDL_KEYDOWN, SDL_KEYUP, SDLK_u, SDLK_i, SDLK_o, SDLK_k, SDLK_j, SDLK_l, load_image,
)

from character import Character
from eclipse_hunt import arc, faded
from nox_magic import PactAwakening, RiftEcho, RuneBolt, RuneJudgment, page, rune_circle
from abyssal_apocalypse import AbyssalApocalypse


@dataclass
class SpellCast:
    kind: str
    facing: int
    empowered: bool = False
    age: float = 0
    released: bool = False


class Nox(Character):
    CRIMSON_ENABLED = False
    TRIGGER_WAVE = PactAwakening
    HUMAN_SHEET = 'assets/nox/human.png'
    DEMON_SHEET = 'assets/nox/demon.png'
    SPRITE_SIZE = 256
    DEMON_SIZE = 288
    FOOT_ANCHORS = ((.98, .98, .98, .98), (.916, .913, .916, .913),
                    (.98, .977, .974, .974), (.96, .90, .835, .96))
    DEMON_ANCHORS = ((.955, .955, .952, .955), (.893, .89, .893, .90),
                     (.945, .942, .936, .945), (.942, .90, .79, .942))
    SPELL_KEYS = {SDLK_u: 'bolt', SDLK_i: 'lance', SDLK_o: 'blink', SDLK_k: 'judgment'}
    CAST_TIMES = {'bolt': (.13, .34), 'lance': (.30, .52), 'blink': (.09, .26),
                  'judgment': (.28, .52)}
    COOLDOWNS = {'lance': 1.8, 'blink': 1.3, 'judgment': 3.8}
    SKILL_HUD = (('I', '룬 랜스', 'lance_cooldown'), ('O', '금서 이동', 'blink_cooldown'),
                 ('K', '금서의 심판', 'judgment_cooldown'),
                 ('L', '심연의 묵시록', 'apocalypse_cooldown'))

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.jump_ring = None
        self.jump_ring_age = 0.0
        self.cast = None
        self.bolts, self.impacts, self.judgments, self.rifts = [], [], [], []
        self.lance_cooldown = self.blink_cooldown = self.judgment_cooldown = 0.0
        self.hitstop_remaining = self.shake_remaining = 0.0
        self.magic_age = 0.0
        self.apocalypse = None
        self.apocalypse_cooldown = 0.0

    def _load_images(self):
        self.images = {'human': load_image(self.HUMAN_SHEET), 'demon': load_image(self.DEMON_SHEET)}

    def handle_event(self, event):
        if self.apocalypse is not None and event.type in (SDL_KEYDOWN, SDL_KEYUP):
            if event.type == SDL_KEYUP and event.key in self.pressed_keys:
                self.pressed_keys.remove(event.key)
            elif event.type == SDL_KEYDOWN and event.key not in self.pressed_keys:
                self.pressed_keys.append(event.key)
            self.read_direction()
            return
        if event.type == SDL_KEYDOWN and event.key == SDLK_l and self.demon_remaining > 0:
            if event.key not in self.pressed_keys and not getattr(event, 'repeat', False):
                self.pressed_keys.append(event.key)
                self.start_apocalypse()
            return
        if event.type == SDL_KEYDOWN and event.key == SDLK_l and self.health <= 0:
            return
        if event.type == SDL_KEYDOWN and event.key in self.SPELL_KEYS:
            if event.key in self.pressed_keys:
                return
            self.pressed_keys.append(event.key)
            kind = self.SPELL_KEYS[event.key]
            if self.health > 0 and self.cast is None and getattr(self, kind + '_cooldown', 0) <= 1e-10:
                self.cast = SpellCast(kind, self.face_dir, self.demon_remaining > 0)
                if kind in self.COOLDOWNS:
                    setattr(self, kind + '_cooldown', self.COOLDOWNS[kind])
            return
        if event.type == SDL_KEYDOWN and event.key == SDLK_j and self.health <= 0:
            return
        super().handle_event(event)

    def start_apocalypse(self):
        if (self.health <= 0 or self.apocalypse is not None or self.apocalypse_cooldown > 1e-10
                or not 0 < self.demon_remaining <= self.DEMON_TIME):
            return
        if 'apocalypse' not in self.images:
            self.images['apocalypse'] = load_image('assets/nox/abyssal_apocalypse.png')
            self.images['apocalypse_fx'] = load_image('assets/nox/abyssal_apocalypse_fx.png')
        self.cast = self.shockwave = self.jump_ring = None
        self.bolts.clear()
        self.impacts.clear()
        self.judgments.clear()
        self.rifts.clear()
        self.machine.set_state('IDLE')
        self.reset_animation()
        self.velocity_y = 0
        self.apocalypse = AbyssalApocalypse(self)
        self.apocalypse_cooldown = AbyssalApocalypse.COOLDOWN

    def update(self, dt):
        super().update(dt)
        if self.apocalypse is not None:
            self.demon_remaining = max(.01, self.demon_remaining)

    def start_jump_fx(self):
        super().start_jump_fx()
        self.jump_ring = self.x, self.y
        self.jump_ring_age = 0.0

    def clear_stage_attacks(self):
        if self.apocalypse is not None:
            self.apocalypse.cancel(self)
            self.apocalypse = None
        super().clear_stage_attacks()
        self.jump_ring = None
        self.cast = None
        self.bolts.clear()
        self.impacts.clear()
        self.judgments.clear()
        self.rifts.clear()
        self.lance_cooldown = self.blink_cooldown = self.judgment_cooldown = 0.0
        self.hitstop_remaining = self.shake_remaining = 0.0

    def take_damage(self, amount):
        if self.apocalypse is not None and self.apocalypse.controlling:
            return
        if self.cast and self.cast.kind == 'blink' and self.cast.age < .18:
            return
        super().take_damage(amount)
        if self.health <= 0:
            self.clear_stage_attacks()

    def advance_feedback(self, dt):
        self.shake_remaining = max(0, self.shake_remaining - dt)
        paused = min(dt, self.hitstop_remaining)
        self.hitstop_remaining -= paused
        return dt - paused

    def _move_x(self, distance):
        if self.cast is None or self.cast.kind == 'bolt':
            super()._move_x(distance)

    def _release_spell(self, cast):
        if cast.kind == 'blink':
            self.rifts.append(RiftEcho(self.x, self.y))
            Character._move_x(self, cast.facing * (300 if cast.empowered else 230))
            self.rifts.append(RiftEcho(self.x, self.y))
        elif cast.kind == 'judgment':
            self.judgments.append(RuneJudgment(self, cast.facing, 95 if cast.empowered else 65))
        else:
            x, y = self.x + cast.facing * 52, self.y + 123
            targets = [e for e in self.enemies if e.health > 0
                       and 0 < (e.x - x) * cast.facing <= 1100 and abs(e.y - y) <= 190]
            target = min(targets, key=lambda e: abs(e.x - x), default=None)
            angle = atan2(target.y - y, abs(target.x - x)) if target else 0
            lance = cast.kind == 'lance'
            spreads = (-.11, 0, .11) if cast.empowered and not lance else (0,)
            damage = (90 if cast.empowered else 62) if lance else (20 if cast.empowered else 28)
            for spread in spreads:
                self.bolts.append(RuneBolt(x, y, cast.facing * cos(angle + spread),
                                           sin(angle + spread), damage, lance))

    def _update_step(self, dt):
        self.magic_age += dt
        self.apocalypse_cooldown = max(0, self.apocalypse_cooldown - dt)
        for kind in self.COOLDOWNS:
            attribute = kind + '_cooldown'
            setattr(self, attribute, max(0, getattr(self, attribute) - dt))
        if self.apocalypse is not None:
            if self.apocalypse.update(dt, self):
                self.apocalypse = None
            return
        super()._update_step(dt)
        self.impacts = [impact for impact in self.impacts if impact.update(dt)]
        self.rifts = [rift for rift in self.rifts if rift.update(dt)]
        self.bolts = [bolt for bolt in self.bolts if bolt.update(dt, self)]
        self.judgments = [seal for seal in self.judgments if seal.update(dt, self)]
        if self.cast:
            cast = self.cast
            cast.age += dt
            release, duration = self.CAST_TIMES[cast.kind]
            if not cast.released and cast.age + 1e-10 >= release:
                cast.released = True
                self._release_spell(cast)
            if cast.age + 1e-10 >= duration:
                self.cast = None
        if self.jump_ring:
            self.jump_ring_age += dt
            if self.jump_ring_age >= .38:
                self.jump_ring = None

    def _draw_body(self):
        row = {'IDLE': 0, 'RUN': 1, 'JUMP': 3}[self.state]
        frame, facing = self.frame, self.face_dir
        if self.cast:
            row, facing = 2, self.cast.facing
            frame = min(3, int(self.cast.age / self.CAST_TIMES[self.cast.kind][1] * 4))
        forms = [('demon' if self.demon_remaining > 0 else 'human', 1)]
        if self.demon_remaining > self.DEMON_TIME:
            progress = max(0, min(1, 1 - (self.demon_remaining - self.DEMON_TIME) / self.MORPH_TIME))
            forms = [('human', 1 - progress), ('demon', progress)]
        for form, alpha in forms:
            sheet = self.images[form]
            left, right = (round(i * sheet.w / 4) for i in (frame, frame + 1))
            top, bottom = (round(i * sheet.h / 4) for i in (row, row + 1))
            size = self.DEMON_SIZE if form == 'demon' else self.SPRITE_SIZE
            anchors = self.DEMON_ANCHORS if form == 'demon' else self.FOOT_ANCHORS
            sheet.opacify(alpha * (.35 if self.cast and self.cast.kind == 'blink' else 1))
            sheet.clip_composite_draw(left, sheet.h - bottom, right - left, bottom - top,
                                      0, 'h' if facing < 0 else '', self.x,
                                      self.y + (anchors[row][frame] - .5) * size, size, size)
            sheet.opacify(1)

    def draw(self):
        if self.apocalypse is not None:
            self.apocalypse.draw(self)
            return
        if self.shockwave:
            self.shockwave.draw()
        if self.demon_remaining > 0:
            for i in range(3):
                a = self.magic_age * 1.7 + i * 2.1
                page(self.x + cos(a) * 77, self.y + 173 + sin(a) * 40, 17, a * .3, .8)
        for rift in self.rifts:
            rift.draw()
        if self.jump_ring:
            x, y = self.jump_ring
            t = self.jump_ring_age / .38
            arc(x, y + 4, 22 + 65 * t, faded((138, 255, 221), 1 - t), squash=.28, width=2)
            arc(x, y + 6, 16 + 48 * t, faded((69, 194, 176), 1 - t), squash=.28)
        self._draw_body()
        if self.cast and self.cast.kind != 'blink':
            charge = min(1, self.cast.age / self.CAST_TIMES[self.cast.kind][0])
            rune_circle(self.x + self.cast.facing * 54, self.y + 124,
                        20 + charge * (35 if self.cast.kind == 'lance' else 18), self.cast.age * 3)
        for seal in self.judgments:
            seal.draw()
        for bolt in self.bolts:
            bolt.draw()
        for impact in self.impacts:
            impact.draw()
