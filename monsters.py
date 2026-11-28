from math import hypot, pi, sin

from pico2d import draw_circle, draw_line, draw_rectangle


class Monster:
    MAX_HEALTH = 100
    HIT_RADIUS = 32
    SIZE = (108, 108)
    DRAW_SCALE = 1.8
    # 지상 몬스터는 중심에서 발까지의 기존 거리를 기준으로 확대합니다.
    FOOT_OFFSET = 0
    RANGE = 360
    WINDUP = 0.55
    RECOVERY = 2.0
    DAMAGE = 8
    PULL_FACTOR = 1.0
    MOVE_STYLE = 'walk'
    STRIDE = 70.0

    def __init__(self, image, x, y, player=None):
        self.image = image
        self.x, self.y = x, y
        self.home = (x, y)
        self.player = player
        self.health = self.MAX_HEALTH
        self.age = self.hit_flash = 0.0
        self.phase = 'ready'
        self.timer = 1.2
        self.facing = 1
        self.movement = None
        self.move_distance = 0.0
        self.move_speed = 0.0
        self.move_dx = self.move_dy = 0.0

    def take_damage(self, amount):
        if self.health <= 0 or amount <= 0:
            return
        self.health = max(0, self.health - amount)
        self.hit_flash = 0.22
        # 모든 플레이어 공격은 이 경로로 적에게 실제 피해를 줍니다.
        combo = getattr(self.player, 'combo', None)
        if combo is not None and self.player.health > 0:
            combo.register_hit()

    def pull_toward(self, target_x, distance, player):
        if self.health <= 0 or getattr(self, 'form', None) == 'transforming':
            return
        dx = target_x - self.x
        step = min(abs(dx), distance * self.PULL_FACTOR)
        new_x = self.x + (step if dx > 0 else -step)
        new_x = max(self.HIT_RADIUS, min(player.canvas_width - self.HIT_RADIUS, new_x))
        # 지면 높이는 보존하고 선반 위의 적은 가장자리 밖으로 밀어내지 않습니다.
        support = next((p for p in player.platforms if p.supports(self.x)
                        and min(abs(p.top - (self.y - self.FOOT_OFFSET)),
                                abs(p.top - (self.home[1] - self.FOOT_OFFSET))) < 8), None)
        if support:
            edge = support.width * .46
            new_x = max(support.x - edge, min(support.x + edge, new_x))
            patrol = getattr(self, 'HOP_DISTANCE', 0)
            if patrol:
                # 선반을 순찰하는 적은 다음 도약의 끝점도 선반 안에 남게 합니다.
                home_limit = max(0, edge - patrol)
                new_home = max(support.x - home_limit,
                               min(support.x + home_limit, self.home[0] + new_x - self.x))
                new_x = self.x + new_home - self.home[0]
        displacement = new_x - self.x
        self.x = new_x
        self.home = (self.home[0] + displacement, self.home[1])
        # 도약/돌진의 보간 시작점도 옮겨 다음 갱신에서 원위치로 튀지 않게 합니다.
        for name in ('start_x', 'end_x'):
            if hasattr(self, name):
                setattr(self, name, getattr(self, name) + displacement)
        if self.phase == 'leap':
            self.target = (self.target[0] + displacement, self.target[1])

    def approach(self, dx, dy, speed, dt):
        distance = hypot(dx, dy)
        if distance:
            step = min(1, speed * dt / distance)
            self.x += dx * step
            self.y += dy * step
            self.x = max(self.HIT_RADIUS, min(self.player.canvas_width - self.HIT_RADIUS, self.x))

    def in_range(self, dx, dy):
        return hypot(dx, dy) <= self.RANGE

    def aim(self):
        self.target = (self.player.x, self.player.y + 65)

    def recover(self):
        self.phase, self.timer = 'ready', self.RECOVERY

    def update(self, dt):
        self.move_speed = 0.0
        self.move_dx = self.move_dy = 0.0
        if self.health == 0:
            return
        self.age += dt
        self.hit_flash = max(0, self.hit_flash - dt)
        if getattr(self, 'judgment_suspended', False):
            return
        if self.player is None or self.player.health == 0:
            return
        previous_x, previous_y = self.x, self.y
        self.timer = max(0, self.timer - dt)
        if self.phase == 'ready':
            dx, dy = self.player.x - self.x, self.player.y + 65 - self.y
            self.facing = 1 if dx >= 0 else -1
            self.seek(dx, dy, dt)
            if self.timer == 0 and self.in_range(dx, dy):
                self.aim()
                self.phase, self.timer = 'warning', self.WINDUP
        elif self.phase == 'warning':
            if self.timer == 0:
                self.strike()
        else:
            self.advance_attack(dt)
        self.move_dx, self.move_dy = self.x - previous_x, self.y - previous_y
        distance = hypot(self.move_dx, self.move_dy)
        # 순간이동을 보행으로 집계하지 않습니다.
        if dt > 0 and distance < max(80, 900 * dt):
            self.move_speed = distance / dt
            self.move_distance += distance

    def draw(self):
        if not self.health:
            return
        recoil = 5 * sin(self.hit_flash * 60) if self.hit_flash else 0
        sprite_top = self.draw_sprite(recoil)
        left, top = self.x - 26, sprite_top + 5
        draw_rectangle(left - 2, top - 6, left + 54, top + 2, 34, 16, 22, filled=True)
        color = (255, 231, 183) if self.hit_flash else (232, 89, 62)
        draw_rectangle(left, top - 4, left + 52 * self.health / self.MAX_HEALTH,
                       top, *color, filled=True)
        if self.phase == 'warning':
            charge = 1 - self.timer / self.WINDUP
            draw_circle(self.x, self.y, int(12 + 18 * charge), 255, 182, 80)
            self.draw_warning()

    def movement_frame(self):
        if self.health <= 0:
            return 0
        if self.MOVE_STYLE in ('fly', 'hover'):
            rate = 12 if type(self).__name__ == 'JadeHornet' else 8 if self.MOVE_STYLE == 'fly' else 6
            return int(self.age * rate) % 4
        if self.phase == 'warning':
            return 0
        if self.MOVE_STYLE == 'hop':
            if self.phase != 'ready':
                return 0
            elapsed = self.patrol_time % (self.HOP_TIME + self.REST_TIME)
            return min(3, int(elapsed / self.HOP_TIME * 4)) if elapsed < self.HOP_TIME else 0
        if self.phase == 'leap':
            return 2
        if self.move_speed < .1:
            return 0
        return int(self.move_distance / self.STRIDE * 4) % 4

    def draw_sprite(self, recoil):
        width, height = self.SIZE
        center_y = self.y + self.FOOT_OFFSET * (self.DRAW_SCALE - 1)
        if self.movement is not None:
            self.movement.draw(self, self.movement_frame(), recoil)
        else:
            self.image.clip_composite_draw(0, 0, self.image.w, self.image.h, 0,
                                          'h' if self.facing < 0 else '',
                                          self.x + recoil, center_y,
                                          width * self.DRAW_SCALE, height * self.DRAW_SCALE)
        return center_y + height * self.DRAW_SCALE / 2

    def draw_warning(self):
        pass


class ChainHound(Monster):
    MOVE_STYLE = 'run'
    STRIDE = 90.0
    SIZE = (164, 130)
    FOOT_OFFSET = 52
    MAX_HEALTH = 75
    RANGE = 320

    def in_range(self, dx, dy):
        return abs(dx) <= self.RANGE and abs(dy) < 65

    def seek(self, dx, dy, dt):
        self.approach(dx, 0, 86, dt)

    def draw_warning(self):
        draw_line(self.x, self.y - 12, self.x + self.facing * 300, self.y - 12, 238, 120, 64)

    def strike(self):
        self.phase, self.timer = 'charge', 0.5

    def advance_attack(self, dt):
        self.approach(self.facing * 660 * dt, 0, 660, dt)
        if abs(self.player.x - self.x) < 65 and abs(self.player.y + 48 - self.y) < 58:
            self.player.take_damage(self.DAMAGE)
            self.recover()
        elif self.timer == 0:
            self.recover()


class Gargoyle(Monster):
    MOVE_STYLE = 'fly'
    STRIDE = 110.0
    SIZE = (142, 122)
    RANGE = 400
    WINDUP = 0.65

    def seek(self, dx, dy, dt):
        self.approach(dx - self.facing * 110, dy + 175, 100, dt)

    def draw_warning(self):
        draw_line(self.x, self.y, *self.target, 216, 118, 110)

    def strike(self):
        self.phase = 'dive'

    def advance_attack(self, dt):
        dx, dy = self.target[0] - self.x, self.target[1] - self.y
        self.approach(dx, dy, 530, dt)
        if hypot(self.player.x - self.x, self.player.y + 65 - self.y) < 55:
            self.player.take_damage(self.DAMAGE)
            self.recover()
        elif hypot(dx, dy) <= 530 * dt:
            self.recover()


class BellExecutioner(Monster):
    MOVE_STYLE = 'heavy'
    STRIDE = 110.0
    SIZE = (166, 180)
    DRAW_SCALE = 2.025
    FOOT_OFFSET = 78
    MAX_HEALTH = 160
    HIT_RADIUS = 54
    WINDUP = 0.85
    RANGE = 165
    DAMAGE = 18
    SLAM_DURATION = 0.16
    IMPACT_DURATION = 0.36

    def __init__(self, image, x, y, player=None, slam_image=None):
        super().__init__(image, x, y, player)
        self.slam_image = slam_image

    def seek(self, dx, dy, dt):
        self.approach(dx, 0, 58, dt)

    def draw_warning(self):
        draw_line(self.x - self.RANGE, self.player.ground_y, self.x + self.RANGE,
                  self.player.ground_y, 255, 191, 93)

    def strike(self):
        self.phase, self.timer = 'slam', self.SLAM_DURATION

    def advance_attack(self, dt):
        if self.timer > 0:
            return
        if self.phase == 'slam':
            self.phase, self.timer = 'impact', self.IMPACT_DURATION
            if abs(self.player.x - self.x) <= self.RANGE and self.player.y < self.player.ground_y + 72:
                self.player.take_damage(self.DAMAGE)
        elif self.phase == 'impact':
            self.recover()
            self.timer = self.RECOVERY - self.IMPACT_DURATION

    def draw_sprite(self, recoil):
        if self.slam_image is None or self.phase == 'ready':
            return super().draw_sprite(recoil)
        ground = self.player.ground_y
        frame = 0
        if self.phase == 'slam':
            frame = 1
        elif self.phase == 'impact':
            frame = 2
        sheet = self.slam_image
        frame_width = sheet.w // 3
        # 세 포즈의 발이 같은 바닥선에 닿도록 아틀라스 여백을 보정합니다.
        height = 240 * self.DRAW_SCALE
        width = height * frame_width / sheet.h
        self.slam_image.clip_composite_draw(
            frame * frame_width, 0, frame_width, sheet.h, 0,
            'h' if self.facing < 0 else '', self.x + recoil,
            ground + height * 0.5 - height * 0.045, width, height)
        if self.phase == 'impact':
            progress = 1 - self.timer / self.IMPACT_DURATION
            radius = 20 + (self.RANGE - 20) * progress
            for side in (-1, 1):
                edge = self.x + side * radius
                draw_line(self.x, ground + 3, edge, ground + 3, 255, 191, 93)
                draw_line(edge - side * 20, ground + 4, edge, ground + 18 * (1 - progress),
                          255, 139, 57)
                for shard in range(3):
                    x = self.x + side * radius * (0.4 + shard * 0.3)
                    y = ground + 8 + (30 + shard * 14) * sin(progress * pi)
                    size = 4 * (1 - progress)
                    draw_rectangle(x - size, y - size, x + size, y + size,
                                   226, 156, 85, filled=True)
        # 세 프레임에서 주먹 또는 머리가 닿는 높이입니다(발 기준).
        return ground + height * (0.955, 0.75, 0.53)[frame]


class ChoirShade(Monster):
    MOVE_STYLE = 'hover'
    SIZE = (112, 134)
    RANGE = 430
    WINDUP = 1.0
    RECOVERY = 3.4
    DAMAGE = 12

    def seek(self, dx, dy, dt):
        self.y = self.home[1] + 8 * sin(2 * self.age)

    def draw_warning(self):
        draw_circle(*self.target, 68, 213, 132, 255)

    def strike(self):
        if hypot(self.player.x - self.target[0], self.player.y + 65 - self.target[1]) <= 68:
            self.player.take_damage(self.DAMAGE)
        # 순간이동 후 다시 조준할 시간을 줍니다.
        self.x = max(70, min(self.player.canvas_width - 70, self.target[0] + self.facing * 205))
        self.home = (self.x, self.target[1] + 90)
        self.y = self.home[1]
        self.recover()
